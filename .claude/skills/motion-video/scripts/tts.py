"""Text-to-speech + timing kata.

Prinsip anti-drift: durasi scene SELALU diukur dari file audio hasil TTS (ffprobe),
tidak pernah ditebak. Timing kata (untuk cue animasi) berasal dari:
  1. boundary asli dari engine (edge), dikoreksi terhadap audio yang terukur (boundary_lag) -> akurat ~30ms
  2. 'anchored': kata dipetakan ke jeda nyata di audio (silencedetect) -> ~100ms
  3. 'estimated': proporsional terhadap rentang bicara yang terukur   -> ~150-250ms
"""
import asyncio
import hashlib
import json
import math
import os
import re
import shutil
import zlib
import struct
import subprocess
import wave

SR = 48000


def sh(cmd, **kw):
    return subprocess.run(cmd, check=True, capture_output=True, text=True, **kw)


def duration(path):
    r = sh(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", path])
    return float(r.stdout.strip())


def to_wav(src, dst):
    sh(["ffmpeg", "-y", "-v", "error", "-i", src, "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s16le", dst])


def trim_tail(wav):
    """Buang hening di ekor saja (offset kata di depan tidak berubah)."""
    tmp = wav + ".t.wav"
    sh(["ffmpeg", "-y", "-v", "error", "-i", wav, "-af",
        "areverse,silenceremove=start_periods=1:start_duration=0:start_threshold=-48dB:detection=peak,areverse",
        "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s16le", tmp])
    os.replace(tmp, wav)


norm = lambda s: re.sub(r"[^\w]", "", s.lower())


# ---------------------------------------------------------------- providers
def _edge(text, cfg, out_wav):
    try:
        import edge_tts
    except ImportError:
        raise SystemExit("edge-tts belum terpasang: pip install edge-tts")

    # edge-tts tidak membaca variabel lingkungan sendiri; jaringan kantor/cloud sering lewat proxy
    proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy") or None

    async def go(mp3):
        com = edge_tts.Communicate(text, cfg.get("voice", "id-ID-ArdiNeural"), rate=cfg.get("rate", "+0%"),
                                   pitch=cfg.get("pitch", "+0Hz"), volume=cfg.get("volume", "+0%"),
                                   boundary="WordBoundary", proxy=proxy)
        bounds = []
        with open(mp3, "wb") as f:
            async for ch in com.stream():
                if ch["type"] == "audio":
                    f.write(ch["data"])
                elif ch["type"] == "WordBoundary":
                    bounds.append({"text": ch["text"], "s": ch["offset"] / 1e7, "e": (ch["offset"] + ch["duration"]) / 1e7})
        return bounds

    mp3 = out_wav + ".mp3"
    last = None
    for attempt in range(4):
        try:
            bounds = asyncio.run(go(mp3))
            if os.path.getsize(mp3) < 500:
                raise RuntimeError("audio kosong dari edge-tts")
            to_wav(mp3, out_wav)
            os.remove(mp3)
            return bounds
        except Exception as e:  # jaringan putus dll
            last = e
            import time
            time.sleep(1.5 * (attempt + 1))
    raise SystemExit(f"edge-tts gagal setelah 4 percobaan: {last}\n"
                     "Cek koneksi internet, atau pakai provider 'files' (audio sendiri) / 'espeak'.")


def _espeak(text, cfg, out_wav):
    exe = shutil.which("espeak-ng") or shutil.which("espeak")
    if not exe:
        raise SystemExit("espeak-ng tidak ditemukan (apt install espeak-ng)")
    tmp = out_wav + ".raw.wav"
    sh([exe, "-v", cfg.get("voice", "id"), "-s", str(cfg.get("wpm", 150)), "-w", tmp, text])
    to_wav(tmp, out_wav)
    os.remove(tmp)
    return None


def _files(project, sid, out_wav):
    d = os.path.join(project, "audio")
    for ext in ("wav", "mp3", "m4a", "ogg", "flac", "aac"):
        p = os.path.join(d, f"{sid}.{ext}")
        if os.path.exists(p):
            to_wav(p, out_wav)
            return None
    raise SystemExit(f"provider 'files': audio/{sid}.(wav|mp3|m4a|ogg|flac) tidak ditemukan")


def _mock(tokens, out_wav):
    """Suara sintetis (bukan ucapan) dengan timing kata EXACT. Untuk dry-run/uji sinkronisasi."""
    samples, t, bounds = [], 0.0, []
    pad = lambda sec: samples.extend([0] * int(sec * SR))
    pad(0.08)
    t = 0.08
    for w in tokens:
        L = max(0.14, len(norm(w)) * 0.062)
        n = int(L * SR)
        f0 = 150 + (zlib.crc32(norm(w).encode()) % 70)
        for i in range(n):
            x = i / SR
            env = math.sin(math.pi * i / n) ** 0.6
            v = (math.sin(2 * math.pi * f0 * x + 2 * math.sin(2 * math.pi * 5 * x)) * .55
                 + math.sin(2 * math.pi * f0 * 2 * x) * .25 + math.sin(2 * math.pi * f0 * 3 * x) * .12)
            samples.append(int(v * env * 9000))
        bounds.append({"text": w, "s": t, "e": t + L})
        t += L
        gap = 0.05 + (0.32 if w[-1:] in ",;:" else 0) + (0.55 if w[-1:] in ".?!" else 0)
        pad(gap)
        t += gap
    pad(0.12)
    with wave.open(out_wav, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(struct.pack("<%dh" % len(samples), *samples))
    return bounds


# ---------------------------------------------------------------- word timing
def silences(wav):
    """-> (list[(start,end)], total_dur). end=None bila hening sampai akhir file."""
    r = subprocess.run(["ffmpeg", "-v", "info", "-i", wav, "-af", "silencedetect=noise=-42dB:d=0.09", "-f", "null", "-"],
                       capture_output=True, text=True)
    out, cur = [], None
    for ln in r.stderr.splitlines():
        m = re.search(r"silence_start: (-?[\d.]+)", ln)
        if m:
            cur = max(0.0, float(m.group(1)))
        m = re.search(r"silence_end: ([\d.]+)", ln)
        if m and cur is not None:
            out.append((cur, float(m.group(1))))
            cur = None
    total = duration(wav)
    if cur is not None:
        out.append((cur, None))
    return out, total


def estimate(tokens, wav):
    """Pemetaan kata -> waktu tanpa boundary engine. -> (list[(s,e)], mode)"""
    sil, total = silences(wav)
    s0, e0 = 0.0, total
    inner = []
    for a, b in sil:
        if a <= 0.03 and b is not None:
            s0 = b
        elif b is None:
            e0 = a
        else:
            inner.append((a, b))
    inner = [(a, b) for a, b in inner if b - a >= 0.14]
    weight = lambda w: max(1.0, len(norm(w)) + 1.2)
    n = len(tokens)

    def spread(i0, i1, t0, t1):  # kata i0..i1-1 proporsional dalam [t0,t1]
        tw = sum(weight(tokens[i]) for i in range(i0, i1)) or 1
        res, c = [], t0
        for i in range(i0, i1):
            d = (t1 - t0) * weight(tokens[i]) / tw
            res.append((c, c + d * 0.92))
            c += d
        return res

    for punct, label in ((",.;:?!…", "anchored"), (".?!…", "anchored")):
        cuts = [i + 1 for i, w in enumerate(tokens[:-1]) if w[-1:] in punct]
        if cuts and len(cuts) == len(inner):
            edges = [0] + cuts + [n]
            res = []
            for k in range(len(edges) - 1):
                t0 = s0 if k == 0 else inner[k - 1][1]
                t1 = e0 if k == len(edges) - 2 else inner[k][0]
                res += spread(edges[k], edges[k + 1], t0, t1)
            return res, label
    # proporsional global, jeda tanda baca dihitung sebagai bobot
    pw = lambda w: weight(w) + (4 if w[-1:] in ",;:" else 0) + (8 if w[-1:] in ".?!…" else 0)
    tw = sum(pw(w) for w in tokens) or 1
    res, c = [], s0
    for w in tokens:
        d = (e0 - s0) * pw(w) / tw
        res.append((c, c + weight(w) / pw(w) * d * 0.9))
        c += d
    return res, "estimated"


def map_bounds(spoken, bounds):
    n = len(spoken)
    if len(bounds) == n:
        return [(b["s"], b["e"]) for b in bounds]
    cs = [0]
    for t in spoken:
        cs.append(cs[-1] + len(norm(t)) + 1)
    bc = [0]
    for b in bounds:
        bc.append(bc[-1] + len(norm(b["text"])) + 1)
    starts = []
    for i in range(n):
        f = cs[i] / cs[-1]
        k = min(range(len(bounds)), key=lambda j: abs(bc[j] / bc[-1] - f))
        starts.append(bounds[k]["s"])
    for i in range(1, n):
        starts[i] = max(starts[i], starts[i - 1] + 0.01)
    last = bounds[-1]["e"]
    return [(starts[i], (starts[i + 1] if i + 1 < n else last)) for i in range(n)]


# ---------------------------------------------------------------- public
def boundary_lag(wav, sp):
    """Selisih TETAP antara boundary engine dan bunyi yang benar-benar terdengar. Edge menandai kata ±90 ms sebelum bunyinya
    (jeda tetap dari layanannya), jadi animasi akan muncul terlalu dini. Diukur dari audio itu sendiri: median(akhir hening − awal kata)
    pada kata pertama dan kata sesudah jeda. Di luar 0–250 ms dianggap salah ukur → tidak dikoreksi."""
    ends = [e for _, e in silences(wav)[0] if e is not None]
    diffs = []
    for i, (s, _) in enumerate(sp):
        if i and s - sp[i - 1][1] < 0.08:
            continue
        near = [e - s for e in ends if -0.06 <= e - s <= 0.28]
        if near:
            diffs.append(min(near, key=abs))
    if not diffs:
        return 0.0
    diffs.sort()
    n = len(diffs)
    m = diffs[n // 2] if n % 2 else (diffs[n // 2 - 1] + diffs[n // 2]) / 2
    return round(m, 4) if 0 < m <= 0.25 else 0.0


def synthesize(project, sid, tokens, spoken_text, spoken_starts, cfg):
    """-> dict(audio, duration, words=[{w,s,e}], timing)"""
    provider = cfg.get("provider", "edge")
    cache = os.path.join(project, "build", "cache")
    os.makedirs(cache, exist_ok=True)
    keysrc = {"p": provider, "t": spoken_text, "v": cfg.get("voice"), "r": cfg.get("rate"), "pi": cfg.get("pitch"),
              "vo": cfg.get("volume"), "w": cfg.get("wpm")}
    if provider == "files":
        for ext in ("wav", "mp3", "m4a", "ogg", "flac", "aac"):
            p = os.path.join(project, "audio", f"{sid}.{ext}")
            if os.path.exists(p):
                keysrc["f"] = [os.path.getsize(p), int(os.path.getmtime(p))]
    key = hashlib.sha1(json.dumps(keysrc, sort_keys=True).encode()).hexdigest()[:16]
    wav, meta = os.path.join(cache, key + ".wav"), os.path.join(cache, key + ".json")
    if os.path.exists(wav) and os.path.exists(meta):
        info = json.load(open(meta))
        cached = True
    else:
        cached = False
        spoken = spoken_text.split()
        if provider == "edge":
            bounds = _edge(spoken_text, cfg, wav)
        elif provider == "espeak":
            bounds = _espeak(spoken_text, cfg, wav)
        elif provider == "files":
            bounds = _files(project, sid, wav)
        elif provider == "mock":
            bounds = _mock(spoken, wav)
        else:
            raise SystemExit(f"provider TTS tidak dikenal: {provider} (edge|espeak|files|mock)")
        trim_tail(wav)
        if bounds:
            sp = map_bounds(spoken, bounds)
            timing = "boundaries" if provider != "mock" else "synthetic"
        else:
            sp, timing = estimate(spoken, wav)
        info = {"spoken": sp, "timing": timing}
        json.dump(info, open(meta, "w"))
    if info["timing"] == "boundaries" and "lag" not in info:  # juga untuk cache lama
        info["lag"] = boundary_lag(wav, info["spoken"])
        json.dump(info, open(meta, "w"))
    lag, end = info.get("lag", 0.0), duration(wav)
    sp = [(min(s + lag, end), min(e + lag, end)) for s, e in info["spoken"]]
    words = []
    for i, w in enumerate(tokens):
        a = spoken_starts[i]
        b = (spoken_starts[i + 1] if i + 1 < len(tokens) else len(sp)) - 1
        words.append({"w": w, "s": round(sp[a][0], 4), "e": round(sp[max(a, b)][1], 4)})
    return {"audio": wav, "duration": duration(wav), "words": words, "timing": info["timing"], "cached": cached}
