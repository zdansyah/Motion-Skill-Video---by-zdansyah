#!/usr/bin/env python3
"""Motion Video builder.

  build.py doctor   .                 cek alat yang dibutuhkan (ffmpeg, node, playwright, edge-tts, font)
  build.py brand    <project> --from <kode-proyek-user>   baca warna/tema/font/logo dari proyek user → storyboard
  build.py init     <project>         scaffold proyek baru (--from <kode-proyek-user> sekaligus membaca brand)
  build.py validate <project>         cek storyboard (cepat, tanpa render)
  build.py script   <project>         ekspor naskah bersih → out/naskah.txt (--elevenlabs: + tag <break>)
  build.py plan     <project>         anggaran waktu: perkiraan durasi & jumlah kata vs targetDuration (sebelum TTS)
  build.py audio    <project>         TTS + timeline.json + master audio
  build.py lint     <project>         cek layout di browser (overflow / tabrakan / safe area)
  build.py stills   <project>         screenshot tiap scene + contact sheet (untuk dilihat sebelum render)
  build.py preview  <project>         render cepat 960x540
  build.py render   <project>         render final (1920x1080 landscape / 1080x1920 portrait) + mux + verifikasi
  build.py all      <project>         validate → audio → lint → stills → render → verify
  build.py serve    <project>         buka preview interaktif (audio + scrubber) di http://localhost:8765
"""
import argparse
import copy
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import storyboard as SB  # noqa: E402
import tts as TTS  # noqa: E402
import sfx as SFX  # noqa: E402
import brand as BR  # noqa: E402

SKILL = os.path.dirname(HERE)
SR = 48000
TL_VERSION = 3  # naikkan bila isi timeline.json berubah → proyek lama otomatis dibangun ulang


def pacing(meta):
    """Jeda awal/akhir scene. Dipakai `plan` DAN `audio` supaya perkiraan = kenyataan.
    portrait (TikTok/Reels) = ritme lebih cepat."""
    base = {"lead": 0.35, "tail": 0.5, "cueLead": 0.12} if meta.get("format") == "portrait" else {"lead": 0.5, "tail": 0.7, "cueLead": 0.12}
    return {**base, **meta.get("pacing", {})}


def source_hash(project, sb, provider):
    """Sidik jari semua masukan timeline: storyboard + provider + file audio/musik. Berubah sedikit pun → bangun ulang."""
    sig = [TL_VERSION, provider, sb]
    files = [sb["meta"]["music"]] if sb["meta"].get("music") else []
    d = os.path.join(project, "audio")
    if provider == "files" and os.path.isdir(d):
        files += [os.path.join("audio", f) for f in sorted(os.listdir(d))]
    for f in files:
        p = os.path.join(project, f)
        if os.path.exists(p):
            sig.append([f, os.path.getsize(p), os.stat(p).st_mtime_ns])
    return hashlib.sha1(json.dumps(sig, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def sh(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode:
        sys.exit(f"perintah gagal: {' '.join(cmd[:4])}…\n{r.stderr[-1500:]}")
    return r


def say(*a):
    print(*a, flush=True)


def paths(project):
    b = os.path.join(project, "build")
    os.makedirs(b, exist_ok=True)
    os.makedirs(os.path.join(project, "out"), exist_ok=True)
    return b


# ----------------------------------------------------------------- doctor
def cmd_doctor(a):
    ok = True

    def row(good, name, hint=""):
        nonlocal ok
        ok &= bool(good)
        say(f"  {'✓' if good else '✗'} {name}" + (f"  → {hint}" if hint and not good else ""))

    for exe, hint in (("ffmpeg", "apt install ffmpeg / brew install ffmpeg"), ("ffprobe", "ikut paket ffmpeg"), ("node", "https://nodejs.org (v18+)")):
        row(shutil.which(exe), exe, hint)
    r = subprocess.run(["node", "-e", "require('playwright');console.log('ok')"], capture_output=True, text=True)
    row(r.returncode == 0, "playwright (node)", "npm i -g playwright && npx playwright install chromium")
    try:
        import edge_tts  # noqa: F401
        row(True, "edge-tts (TTS gratis, perlu internet)")
    except ImportError:
        row(False, "edge-tts", "pip install edge-tts  (atau pakai provider 'files')")
    fonts = [os.path.join(SKILL, "player", "fonts", f"Inter-{w}.otf") for w in ("Medium", "SemiBold", "Bold")]
    row(all(os.path.exists(f) for f in fonts), "font Inter (dibundel)", "file di player/fonts/ hilang — pasang ulang skill")
    f2 = subprocess.run(["ffmpeg", "-filters"], capture_output=True, text=True).stdout if shutil.which("ffmpeg") else ""
    row(all(x in f2 for x in ("loudnorm", "sidechaincompress", "silencedetect")), "filter ffmpeg (loudnorm, sidechaincompress, silencedetect)")
    say("siap ✓" if ok else "ada yang kurang ✗")
    sys.exit(0 if ok else 1)


# ----------------------------------------------------------------- plan (anggaran waktu, sebelum TTS)
def cmd_plan(a):
    """Perkiraan durasi narasi per scene dari jumlah karakter — untuk menyusun teks yang pas target waktu SEBELUM TTS.
    Perkiraan ±10%; angka pasti baru ada setelah `audio`."""
    sb = SB.load(a.project)
    meta = sb["meta"]
    P = pacing(meta)
    tcfg = meta.get("tts", {})
    cps = float(tcfg.get("cps") or (15.0 if str(meta.get("lang", "id")).lower().startswith("en") else 14.0))
    try:
        cps *= 1 + float(str(tcfg.get("rate", "+0%")).rstrip("%")) / 100
    except ValueError:
        pass
    maxsp = {"maxSpeed": 1.25, **meta.get("fit", {})}["maxSpeed"]
    say(f"anggaran waktu — {cps:.1f} karakter/detik (override: meta.tts.cps), lead+tail per scene\n")
    say(f"{'scene':<12}{'kata':>5}{'perkiraan':>10}{'target':>8}{'kata maks':>10}  status")
    tot = tgt_tot = 0.0
    for sc in sb["scenes"]:
        tokens, _ = SB.parse_narration(sc.get("narration", ""))
        text = " ".join(tokens)
        est = len(text) / cps + 0.35 * sum(text.count(c) for c in ".!?") + 0.15 * sum(text.count(c) for c in ",;:")
        sp = {**P, **sc.get("pacing", {})}
        total = sp["lead"] + est + sp["tail"]
        tg = sc.get("targetDuration")
        if tg:
            avail = tg - sp["lead"] - MIN_TAIL
            wmax = int(len(tokens) * avail * maxsp / est) if est else 0
            wmin = int(len(tokens) * avail * 0.6 / est) if est else 0
            if est > avail * maxsp:
                st = f"TERLALU PANJANG — pangkas ≤ {wmax} kata"
            elif est > avail:
                st = f"muat dengan percepatan {est/avail:.2f}×"
            elif tg - sp["lead"] - est > max(3.0, 0.35 * tg):
                st = f"terlalu sepi — tambah ± {max(0, int(len(tokens)*(avail*0.85-est)/est)) if est else 0} kata"
            else:
                st = "OK"
            tgt_tot += tg
            say(f"{sc['id']:<12}{len(tokens):>5}{est:>9.1f}s{tg:>7.0f}s{wmax:>10}  {st}")
            tot += tg
        else:
            say(f"{sc['id']:<12}{len(tokens):>5}{est:>9.1f}s{'-':>8}{'-':>10}  alami → {total:.1f}s total scene")
            tot += total
    mt = meta.get("targetDuration")
    say(f"\nperkiraan total {tot/60:.1f} menit ({tot:.0f}s)" + (f" · target video {mt/60:.1f} menit ({mt}s)" if mt else ""))
    if mt and abs(tot - mt) > 0.03 * mt:
        say(f"⚠ selisih {tot-mt:+.0f}s dari target. Beri `targetDuration` per scene yang jumlahnya {mt}s, atau pangkas/tambah narasi.")


# ----------------------------------------------------------------- script (naskah bersih)
def cmd_script(a):
    """Ekspor naskah suara tanpa penanda [[cue]] → out/naskah.txt (siap tempel ke ElevenLabs/perekam suara).
    --elevenlabs menambah <break time="0.4s" /> setelah tiap kalimat."""
    import re
    sb = SB.load(a.project)
    os.makedirs(os.path.join(a.project, "out"), exist_ok=True)
    lines = []
    for sc in sb["scenes"]:
        tokens, _ = SB.parse_narration(sc.get("narration", ""))
        if not tokens:
            continue
        text = " ".join(tokens)
        if a.elevenlabs:
            text = re.sub(r"([.!?…])\s+", r'\1 <break time="0.4s" /> ', text)
        lines.append(f"# {sc['id']}" + (f" — {sc['chapter']}" if sc.get("chapter") else "") + f"  ({len(tokens)} kata)\n{text}\n")
    out = os.path.join(a.project, "out", "naskah.txt")
    open(out, "w", encoding="utf-8").write("\n".join(lines))
    say(f"naskah → {out}  — untuk suara sendiri: simpan tiap scene sebagai audio/<id>.mp3 lalu pakai tts.provider = \"files\"")


# ----------------------------------------------------------------- init
def cmd_init(a):
    p = a.project
    os.makedirs(os.path.join(p, "assets"), exist_ok=True)
    os.makedirs(os.path.join(p, "audio"), exist_ok=True)
    f = os.path.join(p, "storyboard.json")
    if os.path.exists(f):
        sys.exit(f"{f} sudah ada")
    demo = json.load(open(os.path.join(SKILL, "examples", "demo", "storyboard.json"), encoding="utf-8"))
    meta = dict(demo["meta"])
    meta["captions"] = None  # WAJIB diputuskan setelah bertanya ke user (true/false)
    meta["format"] = None    # WAJIB: "landscape" | "portrait" — tanyakan user
    sb = {"meta": meta, "scenes": demo["scenes"][:2]}
    shutil.copy(os.path.join(SKILL, "examples", "demo", "assets", "logo.svg"), os.path.join(p, "assets", "logo.svg"))  # placeholder, ganti logo user
    meta["title"] = "Judul video"
    meta.pop("brand", None)   # nama brand milik user, jangan bawa nama contoh skill
    meta.pop("pronounce", None)
    meta["theme"] = None      # WAJIB: "dark" | "light" — dari proyek user; tanyakan bila proyek punya dua tema
    meta.pop("accent2", None)
    json.dump(sb, open(f, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    say(f"proyek dibuat di {p}")
    if a.src:
        cmd_brand(a)
    else:
        say("⚠ identitas visual belum dibaca. Jika ada kode/proyek user: build.py brand " + p + " --from <folder-proyek-user>")
    say(f"lalu edit storyboard.json dan jalankan: build.py all {p}")


# ----------------------------------------------------------------- brand
def cmd_brand(a):
    if not a.src:
        sys.exit("pakai: build.py brand <proyek-video> --from <folder-kode-proyek-user>")
    src = os.path.abspath(a.src)
    if not os.path.isdir(src):
        sys.exit(f"folder tidak ada: {src}")
    o = BR.analyze(src)
    f = os.path.join(a.project, "storyboard.json")
    if not os.path.exists(f):
        sys.exit(f"{f} belum ada — jalankan init dulu")
    sb = json.load(open(f, encoding="utf-8"))
    meta = sb["meta"]
    pal = {k: o["themes"][k] for k in ("light", "dark") if o["hasLight" if k == "light" else "hasDark"]} or o["themes"]
    meta["palette"] = pal
    meta.pop("accent", None)
    meta.pop("accent2", None)
    meta["brandSource"] = src
    meta["themeOptions"] = sorted(pal)
    meta["theme"] = o["defaultTheme"] if not o["askTheme"] else None
    # logo
    if o["logos"]:
        lg = o["logos"][0]
        dst = os.path.join("assets", "logo" + os.path.splitext(lg)[1].lower())
        os.makedirs(os.path.join(a.project, "assets"), exist_ok=True)
        shutil.copy(lg, os.path.join(a.project, dst))
        meta["logo"] = dst
    elif meta.get("logo") == "assets/logo.svg":
        meta.pop("logo", None)  # jangan pakai logo contoh skill sebagai logo user
        o["notes"].append("logo tidak ditemukan — logo contoh dihapus; minta file logo ke user")
    # font
    fam, files = o["font"]["family"], dict(o["font"]["files"])
    if fam and not files and not a.no_download:
        files = BR.fetch_google_font(fam, os.path.join(a.project, "assets", "fonts"))
        if files:
            o["notes"].append(f"font {fam} diunduh dari Google Fonts ({', '.join(sorted(files))})")
        else:
            o["notes"].append(f"font {fam} tidak bisa diunduh — video memakai Inter bawaan (sebutkan ke user, atau minta file font)")
    if fam and files:
        fd = os.path.join(a.project, "assets", "fonts")
        os.makedirs(fd, exist_ok=True)
        rel = {}
        for w, fp in files.items():
            if os.path.dirname(os.path.abspath(fp)) != os.path.abspath(fd):
                shutil.copy(fp, os.path.join(fd, os.path.basename(fp)))
            rel[w] = os.path.join("assets", "fonts", os.path.basename(fp))
        meta["font"] = {"family": fam, "files": rel}
    else:
        meta.pop("font", None)
    json.dump(sb, open(f, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    json.dump(o, open(os.path.join(a.project, "brand.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    say(BR.report(o))
    say(f"\n→ storyboard.json diperbarui: meta.palette ({', '.join(pal)}), logo, font. Laporan lengkap: brand.json")
    if o["askTheme"]:
        say("➜ TANYAKAN user: \"Proyek Anda punya tema terang dan gelap — videonya mau DARK atau LIGHT?\" lalu isi meta.theme")


# ----------------------------------------------------------------- validate
def cmd_validate(a, quiet=False):
    sb = SB.load(a.project)
    errs, warns = SB.validate(sb, a.project)
    for w in warns:
        say("  ⚠", w)
    for e in errs:
        say("  ✗", e)
    n = len(sb.get("scenes", []))
    if errs:
        sys.exit(f"validate: {len(errs)} error, {len(warns)} peringatan ({n} scene)")
    if not quiet:
        say(f"validate OK — {n} scene, {len(warns)} peringatan")
    return sb


# ----------------------------------------------------------------- fit ke target waktu
MIN_TAIL = 0.35  # detik hening minimum setelah kata terakhir


def fit_scene(sc, sp, fps, meta, audio, adur, words, tokens, b, i, errors):
    """Pas-kan scene ke `targetDuration` (detik, exact ke frame).
    Terlalu panjang -> percepat suara (atempo, nada tetap) sampai muat, maks fit.maxSpeed (1.25).
    Terlalu pendek  -> sisa waktu jadi hening di akhir (peringatan bila terlalu kosong).
    Return: (audio, adur, words, frames, info)"""
    target = sc.get("targetDuration")
    if not target:
        return audio, adur, words, None, {}
    fc = {"maxSpeed": 1.25, **meta.get("fit", {})}
    frames = round(target * fps)
    dur = frames / fps
    info = {"target": target, "speed": 1.0}
    if not adur:
        return audio, adur, words, frames, info
    avail = dur - sp["lead"] - MIN_TAIL
    if avail < 1:
        errors.append(f"[{sc['id']}] targetDuration {target}s terlalu pendek untuk lead {sp['lead']}s + narasi")
        return audio, adur, words, frames, info
    if adur > avail + 1e-6:
        f = adur / avail
        if f > fc["maxSpeed"]:
            fit_words = max(1, int(len(tokens) * avail * fc["maxSpeed"] / adur))
            errors.append(f"[{sc['id']}] narasi {adur:.1f}s tidak muat di {target}s (butuh percepatan {f:.2f}×, maks {fc['maxSpeed']}×). "
                          f"Pangkas jadi ≤ {fit_words} kata (sekarang {len(tokens)}), atau naikkan targetDuration ke ≥ {sp['lead']+MIN_TAIL+adur/fc['maxSpeed']:.0f}s")
            return audio, adur, words, frames, info
        out = os.path.join(b, f"fit_{i:03d}.wav")
        sh(["ffmpeg", "-y", "-v", "error", "-i", audio, "-af", f"atempo={f:.5f}", "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s16le", out])
        new = TTS.duration(out)
        real = adur / new
        words = [{"w": w["w"], "s": w["s"] / real, "e": w["e"] / real} for w in words]
        audio, adur = out, new
        info["speed"] = round(real, 3)
        if real > 1.15:
            say(f"  ⚠ [{sc['id']}] suara dipercepat {real:.2f}× agar pas {target}s — terdengar cepat; lebih baik pangkas narasi")
    slack = dur - sp["lead"] - adur
    if slack > max(3.0, 0.35 * dur):
        say(f"  ⚠ [{sc['id']}] sisa hening {slack:.1f}s dari {target}s — tambah narasi (~{int(len(tokens)*slack/max(adur,1))} kata) atau kecilkan targetDuration")
    return audio, adur, words, frames, info


# ----------------------------------------------------------------- gerak: transisi & teks kinetik
TR_DUR = {"slide": 0.6, "wipe": 0.7, "zoom": 0.6, "fade": 0.5, "morph": 0.7, "none": 0.0}


def transition(prev, S, meta):
    """Transisi MASUK ke scene S, berpusat di batas scene (separuh di hening akhir scene lama, separuh di hening awal scene baru)
    → durasi scene & audio tidak berubah. 'auto' = tata bahasa tetap: bab baru → wipe, penekanan → zoom, lanjutan → slide."""
    if prev is None:
        return {"type": "none", "dur": 0.0}
    tr = S.get("transition") or meta.get("transition") or "auto"
    tr = {"type": tr} if isinstance(tr, str) else dict(tr)
    if tr["type"] == "auto":
        if meta.get("motion") == "calm":
            tr["type"] = "fade"
        else:
            tr["type"] = {"section": "wipe", "title": "wipe", "outro": "wipe", "kinetic": "zoom", "quote": "zoom", "stats": "zoom"}.get(S["layout"], "slide")
    d = TR_DUR[tr["type"]]
    if d:  # jangan sampai scene lama bergerak pergi saat suaranya masih bicara
        quiet = prev["duration"] - prev["lead"] - prev["audioDur"] if prev["audioDur"] else prev["duration"] / 2
        d = max(0.24, min(d, 2 * quiet))
    return {**tr, "dur": round(d, 3)}


def word_times(text, k, end, tokens, words, sp, at0):
    """Waktu tampil tiap kata `text` = saat kata yang SAMA diucapkan di tokens[k:end]. -> (waktu[], jumlah kata yang cocok)"""
    at, last, hits = [], at0 - 0.07, 0
    for w in str(text).replace("*", "").split():
        hit = next((i for i in range(k, end) if TTS.norm(tokens[i]) == TTS.norm(w) and TTS.norm(w)), None)
        if hit is not None:
            last, k, hits = max(last, sp["lead"] + words[hit]["s"] - sp["cueLead"]), hit + 1, hits + 1
        else:
            last += 0.07
        at.append(round(max(last, at0), 3))
    return at, hits


def demo_times(S, project):
    """Ukuran screenshot + waktu klik tiap ketukan (dipakai gambar DAN bunyi klik)."""
    for s in S["screens"]:
        s["w"], s["h"] = SB.image_size(os.path.join(project, s["src"]))
    its = S["items"]
    for j, it in enumerate(its):
        done = it["at"] + 0.6
        if it["do"] == "tap":
            it["clickAt"] = round(it["at"] + SB.TAP, 3)
            done = it["clickAt"] + 0.45
        nxt = its[j + 1]["at"] if j + 1 < len(its) else S["duration"] - 0.8
        if nxt < done:
            say(f"  ⚠ [{S['id']}] aksi demo {j + 1} terpotong {done - nxt:.1f}s oleh " + ("aksi berikutnya" if j + 1 < len(its) else "akhir scene") + " — beri jarak cue atau tambah narasi")


def kinetic_times(S, sc, tokens, cues, words, sp):
    items = S.get("items") or []
    starts = [cues.get(it.get("cue"), 0) for it in sc.get("items", [])]
    for j, it in enumerate(items):
        end = starts[j + 1] if j + 1 < len(starts) else len(tokens)
        at, _ = word_times(it.get("text", ""), starts[j], end, tokens, words, sp, it["at"])
        it["wordAt"] = at
        nxt = items[j + 1]["at"] if j + 1 < len(items) else S["duration"]
        if at and nxt - at[-1] < 0.6:
            say(f"  ⚠ [{S['id']}] teks kinetik {j + 1} hanya terbaca {nxt - at[-1]:.1f}s setelah lengkap — persingkat teksnya atau beri jarak cue")


# ----------------------------------------------------------------- audio + timeline
def cmd_audio(a):
    sb = cmd_validate(a, quiet=True)
    b = paths(a.project)
    meta = sb["meta"]
    fps = meta.get("fps", 30)
    portrait = meta.get("format") == "portrait"
    W_, H_ = (1080, 1920) if portrait else (1920, 1080)
    P = pacing(meta)
    src = source_hash(a.project, sb, a.provider or meta.get("tts", {}).get("provider", "edge"))  # sebelum meta diisi nilai bawaan
    cfg = dict(meta.get("tts", {}))
    cfg.setdefault("provider", "edge")
    if a.provider:
        cfg["provider"] = a.provider
    say(f"format={meta.get('format')} {W_}x{H_} · TTS: provider={cfg['provider']} voice={cfg.get('voice','-')} fps={fps}")

    t, out, finals, report, fit_errors = 0.0, [], [], [], []
    for i, sc in enumerate(sb["scenes"]):
        sp = {**P, **sc.get("pacing", {})}
        tokens, cues = SB.parse_narration(sc.get("narration", ""))
        words, adur, timing = [], 0.0, "-"
        if tokens:
            text, starts = SB.spoken_tokens(tokens, meta.get("pronounce"))
            r = TTS.synthesize(a.project, sc["id"], tokens, text, starts, cfg)
            adur, words, timing = r["duration"], r["words"], r["timing"] + (" (cache)" if r["cached"] else "")
            audio = r["audio"]
        else:
            audio = None
        audio, adur, words, fit_frames, fit = fit_scene(sc, sp, fps, meta, audio, adur, words, tokens, b, i, fit_errors)
        raw = sp["lead"] + adur + sp["tail"]
        if sc.get("hold"):
            raw = max(raw, sc["hold"])
        frames = fit_frames if fit_frames else math.ceil(raw * fps - 1e-9)
        dur = frames / fps
        S = copy.deepcopy(sc)
        S.pop("narration", None)
        S.update(start=round(t, 6), duration=round(dur, 6), frames=frames, lead=sp["lead"], audioDur=round(adur, 4),
                 words=[{"w": w["w"], "s": round(w["s"] + sp["lead"], 4), "e": round(w["e"] + sp["lead"], 4)} for w in words],
                 timing=timing, **({"target": fit["target"], "speed": fit["speed"]} if fit else {}))
        ctime = {n: max(0.2, sp["lead"] + words[idx]["s"] - sp["cueLead"]) for n, idx in cues.items()}
        S["cues"] = {n: round(v, 3) for n, v in ctime.items()}

        def setat(node, key, name):
            node[key] = round(ctime[name], 3)
        SB.walk_cues(S, setat)
        # item tanpa cue: bagi rata sepanjang ucapan (peringatan sudah muncul di validate)
        for key in ("items",):
            its = S.get(key) or []
            for j, it in enumerate(its):
                if isinstance(it, dict) and "at" not in it:
                    if S["layout"] == "kinetic" and j == 0:
                        it["at"] = 0.2  # hook: kalimat pertama langsung tampil
                        continue
                    span = adur * 0.85 if adur else 2.0
                    it["at"] = round(sp["lead"] + span * (j + 0.5) / max(1, len(its)), 3)
        if S["layout"] == "compare":
            for k, f in (("left", 0.12), ("right", 0.55)):
                if "at" not in S.get(k, {}):
                    S.setdefault(k, {})["at"] = round(sp["lead"] + adur * f, 3)
        if S["layout"] == "kinetic":
            kinetic_times(S, sc, tokens, cues, words, sp)
        if S["layout"] == "demo":
            demo_times(S, a.project)
        if S["layout"] == "quote" and "textAt" in S:  # kutipan yang memang diucapkan → kata demi kata mengikuti suara
            wt, hits = word_times(S["text"], cues[sc["textCue"]], len(tokens), tokens, words, sp, S["textAt"])
            if hits >= 0.7 * len(wt):
                S["textWordAt"] = wt
        S["transition"] = transition(out[-1] if out else None, S, meta)
        # pemeriksaan urutan & kedekatan dengan akhir scene
        ats = [(it.get("at"), j + 1) for j, it in enumerate(S.get("items") or []) if isinstance(it, dict)]
        for (x, jx), (y, jy) in zip(ats, ats[1:]):
            if x is not None and y is not None and y < x - 0.01:
                print(f"  ⚠ [{sc['id']}] item {jy} muncul SEBELUM item {jx} — urutan cue terbalik", flush=True)
        late = [x for x, _ in ats if x is not None and x > dur - 0.9]
        if late:
            print(f"  ⚠ [{sc['id']}] ada cue di {max(late):.2f}s, terlalu dekat akhir scene ({dur:.2f}s)", flush=True)
        out.append(S)

        # audio scene final: lead (hening) + suara + tail, panjang PERSIS = dur
        fw = os.path.join(b, f"scene_{i:03d}.wav")
        if audio:
            sh(["ffmpeg", "-y", "-v", "error", "-i", audio, "-af",
                f"adelay={int(round(sp['lead']*SR))}S:all=1,apad=whole_dur={dur:.6f}", "-t", f"{dur:.6f}",
                "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s16le", fw])
        else:
            sh(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"anullsrc=r={SR}:cl=mono", "-t", f"{dur:.6f}",
                "-c:a", "pcm_s16le", fw])
        finals.append(fw)
        report.append((sc["id"], t, dur, adur, timing, len(tokens), fit))
        t += dur

    if fit_errors:
        for e in fit_errors:
            say('  ✗', e)
        sys.exit(f'audio: {len(fit_errors)} scene tidak muat di targetDuration — ringkas narasi lalu ulangi')
    total = round(t, 6)
    # concat tanpa re-encode -> durasi = jumlah persis
    lst = os.path.join(b, "concat.txt")
    open(lst, "w").write("".join(f"file '{os.path.abspath(x)}'\n" for x in finals))
    voice = os.path.join(b, "voice.wav")
    sh(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", voice])
    vd = TTS.duration(voice)
    if abs(vd - total) > 1 / fps:
        sys.exit(f"BUG sinkronisasi: voice.wav {vd:.3f}s ≠ total timeline {total:.3f}s")

    # mix: suara + musik (auto-ducking, opsional) + efek suara (opsional) + loudness → AAC
    final_a = os.path.join(b, "audio_final.m4a")
    af = "loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000"
    sfx_path = None
    if meta.get("sfx"):
        sfx_path = os.path.join(b, "sfx.wav")
        n_ev = SFX.build(sfx_path, total, out)
        say(f"sfx: {n_ev} efek (whoosh transisi, pop momen penting, klik demo) tepat di waktu visual")
    if not meta.get("music") and not sfx_path:
        cmd = ["ffmpeg", "-y", "-v", "error", "-i", voice, "-af", af, "-t", f"{total:.6f}", "-c:a", "aac", "-b:a", "192k", final_a]
    else:
        cmd, fc, mixl, k = ["ffmpeg", "-y", "-v", "error", "-i", voice], "", ["[v]"], 1
        if meta.get("music"):
            mv = float(meta.get("musicVolume", 0.14))
            fade = f"afade=t=in:d=2,afade=t=out:st={max(0,total-3):.3f}:d=3"
            cmd += ["-stream_loop", "-1", "-i", os.path.join(a.project, meta["music"])]
            fc += f"[0:a]asplit=2[v][sc];[{k}:a]volume={mv},{fade}[m];[m][sc]sidechaincompress=threshold=0.04:ratio=10:attack=30:release=500[d];"
            mixl.append("[d]")
            k += 1
        else:
            fc += "[0:a]anull[v];"
        if sfx_path:
            cmd += ["-i", sfx_path]
            fc += f"[{k}:a]volume={float(meta.get('sfxVolume', 0.6))}[x];"
            mixl.append("[x]")
        fc += "".join(mixl) + f"amix=inputs={len(mixl)}:duration=first:normalize=0,{af}[a]"
        cmd += ["-filter_complex", fc, "-map", "[a]", "-t", f"{total:.6f}", "-c:a", "aac", "-b:a", "192k", final_a]
    sh(cmd)

    tl = {"meta": {k: meta.get(k) for k in ("title", "lang", "theme", "accent", "palette", "logo", "brand", "captions", "font", "targetDuration", "camera", "maxStaticGap")}
          | {"captionStyle": meta.get("captionStyle") or ("word" if portrait else "phrase"), "motion": meta.get("motion") or "dynamic"},
          "source": {"hash": src, "override": a.provider, "metaProvider": meta.get("tts", {}).get("provider"), "provider": cfg["provider"]},
          "fps": fps, "width": W_, "height": H_, "format": meta.get("format"), "total": total, "frames": sum(s["frames"] for s in out),
          "previewAudio": "build/audio_final.m4a", "scenes": out}
    json.dump(tl, open(os.path.join(b, "timeline.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    say(f"\n{'scene':<14}{'mulai':>8}{'durasi':>8}{'target':>8}{'suara':>8}{'speed':>7}  timing")
    for sid, st, d, ad, tm, n, ft in report:
        tg = f"{ft['target']:.1f}" if ft else "-"
        sp_ = f"{ft['speed']:.2f}×" if ft else "-"
        say(f"{sid:<14}{st:>8.2f}{d:>8.2f}{tg:>8}{ad:>8.2f}{sp_:>7}  {tm if n else 'tanpa narasi'}")
    mt = meta.get("targetDuration")
    if mt:
        diff = total - mt
        flag = "✓" if abs(diff) <= max(0.1, 0.01 * mt) else "⚠"
        say(f"\n{flag} total {total:.2f}s vs target video {mt}s (selisih {diff:+.2f}s)" + ("" if flag == "✓" else " — atur `targetDuration` per scene (jumlahnya harus = target video) atau ubah panjang narasi"))
    m, s = divmod(total, 60)
    say(f"\naudio OK — total {int(m)}:{s:05.2f} ({tl['frames']} frame @ {fps}fps), voice.wav = timeline ±0")
    return tl


# ----------------------------------------------------------------- node render
def node(args):
    r = subprocess.run(["node", os.path.join(HERE, "render.mjs")] + args)
    if r.returncode:
        sys.exit(r.returncode)


def need_timeline(a):
    """Pastikan timeline.json cocok dengan storyboard SEKARANG. Kalau tidak → bangun ulang (TTS yang tidak berubah diambil dari cache)."""
    f = os.path.join(a.project, "build", "timeline.json")
    if not os.path.exists(f):
        return cmd_audio(a)
    src = json.load(open(f, encoding="utf-8")).get("source") or {}
    sb = SB.load(a.project)
    mp = sb.get("meta", {}).get("tts", {}).get("provider")
    if not a.provider and src.get("override") and src.get("metaProvider") == mp:
        a.provider = src["override"]  # lanjutkan provider yang dipakai saat `audio --provider …`
    if src.get("hash") != source_hash(a.project, sb, a.provider or mp or "edge"):
        say("storyboard/audio berubah sejak timeline terakhir → timeline dibangun ulang")
        cmd_audio(a)


def cmd_lint(a):
    need_timeline(a)
    node(["lint", a.project])


def cmd_stills(a):
    """Screenshot tiap scene (saat semua elemen sudah muncul) + contact sheet 6 scene/halaman."""
    need_timeline(a)
    node(["stills", a.project])
    d = os.path.join(a.project, "build", "stills")
    files = sorted(f for f in os.listdir(d) if f.endswith(".png") and f[:3].isdigit())
    for old in os.listdir(d):
        if old.startswith("sheet_"):
            os.remove(os.path.join(d, old))
    tl = json.load(open(os.path.join(a.project, "build", "timeline.json")))
    portrait = tl["height"] > tl["width"]
    tw, th, cols_ = (300, 534, 6) if portrait else (640, 360, 3)
    for k in range(0, len(files), 6):
        chunk = files[k:k + 6]
        cmd = ["ffmpeg", "-y", "-v", "error"]
        for f in chunk:
            cmd += ["-i", os.path.join(d, f)]
        if len(chunk) == 1:
            fc = f"[0:v]scale={tw}:{th}[o]"
        else:
            fc = "".join(f"[{i}:v]scale={tw}:{th}[v{i}];" for i in range(len(chunk)))
            fc += "".join(f"[v{i}]" for i in range(len(chunk))) + f"xstack=inputs={len(chunk)}:layout="
            fc += "|".join(f"{(i % cols_) * (tw + 6)}_{(i // cols_) * (th + 6)}" for i in range(len(chunk))) + ":fill=white[o]"
        out = os.path.join(d, f"sheet_{k // 6 + 1}.png")
        sh(cmd + ["-filter_complex", fc, "-map", "[o]", "-frames:v", "1", out])
        say("contact sheet →", out, "(" + ", ".join(f[4:-4] for f in chunk) + ")")


def cmd_render(a, preview=False):
    need_timeline(a)
    b = paths(a.project)
    tl = json.load(open(os.path.join(b, "timeline.json")))
    if tl["source"]["provider"] == "mock":
        say("⚠ suara masih MOCK (bunyi sintetis, bukan ucapan) — jangan diserahkan sebagai video final")
    silent = os.path.join(b, "video_preview.mp4" if preview else "video.mp4")
    args = ["render", a.project, "--out", silent, "--workers", str(a.workers)]
    if preview:
        args.append("--preview")
    if a.png:
        args.append("--png")
    node(args)
    slug = "".join(c if c.isalnum() else "-" for c in (tl["meta"].get("title") or "video").lower()).strip("-")[:48] or "video"
    final = os.path.join(a.project, "out", ("preview" if preview else slug) + ".mp4")
    if not preview and os.path.exists(final):  # simpan versi lama sebelum menimpa
        arc = os.path.join(a.project, "out", "archive")
        os.makedirs(arc, exist_ok=True)
        stamp = __import__("time").strftime("%Y%m%d-%H%M%S", __import__("time").localtime(os.path.getmtime(final)))
        shutil.move(final, os.path.join(arc, f"{slug}-{stamp}.mp4"))
        say(f"versi lama diarsipkan → out/archive/{slug}-{stamp}.mp4")
    sh(["ffmpeg", "-y", "-v", "error", "-i", silent, "-i", os.path.join(b, "audio_final.m4a"), "-map", "0:v", "-map", "1:a",
        "-c:v", "copy", "-c:a", "copy", "-t", f"{tl['total']:.6f}", "-movflags", "+faststart", final])
    say(f"\nselesai → {final}")
    if not preview:
        if subprocess.run([sys.executable, os.path.join(HERE, "verify.py"), a.project, final]).returncode:
            sys.exit("render: VERIFIKASI GAGAL — video di atas belum layak diserahkan; perbaiki yang bertanda ✗ lalu ulangi")
    return final


def cmd_all(a):
    cmd_validate(a)
    cmd_audio(a)
    if not a.skip_lint:
        cmd_lint(a)
    cmd_stills(a)
    cmd_render(a)


def cmd_serve(a):
    need_timeline(a)
    node(["serve", a.project])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["doctor", "plan", "script", "init", "brand", "validate", "audio", "lint", "stills", "preview", "render", "all", "serve"])
    ap.add_argument("project")
    ap.add_argument("--provider", help="override meta.tts.provider (edge|files|espeak|mock)")
    ap.add_argument("--workers", type=int, default=min(4, os.cpu_count() or 2))
    ap.add_argument("--png", action="store_true", help="frame PNG (lossless, lebih lambat)")
    ap.add_argument("--skip-lint", action="store_true")
    ap.add_argument("--from", dest="src", help="brand/init: folder kode proyek user (sumber warna, tema, font, logo)")
    ap.add_argument("--no-download", action="store_true", help="brand: jangan unduh font Google")
    ap.add_argument("--elevenlabs", action="store_true", help="script: sisipkan tag <break> tiap kalimat")
    a = ap.parse_args()
    a.project = os.path.abspath(a.project)
    {"doctor": cmd_doctor, "plan": cmd_plan, "script": cmd_script, "init": cmd_init, "brand": cmd_brand, "validate": cmd_validate, "audio": cmd_audio, "lint": cmd_lint, "stills": cmd_stills,
     "preview": lambda x: cmd_render(x, True), "render": cmd_render, "all": cmd_all, "serve": cmd_serve}[a.cmd](a)


if __name__ == "__main__":
    main()
