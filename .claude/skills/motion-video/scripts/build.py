#!/usr/bin/env python3
"""Motion Video builder.

  build.py doctor   .                 cek alat yang dibutuhkan (ffmpeg, node, playwright, edge-tts, font)
  build.py init     <project>         scaffold proyek baru
  build.py validate <project>         cek storyboard (cepat, tanpa render)
  build.py audio    <project>         TTS + timeline.json + master audio
  build.py lint     <project>         cek layout di browser (overflow / tabrakan / safe area)
  build.py stills   <project>         screenshot tiap scene + contact sheet (untuk dilihat sebelum render)
  build.py preview  <project>         render cepat 960x540
  build.py render   <project>         render final 1920x1080 + mux + verifikasi
  build.py all      <project>         validate → audio → lint → render → verify
  build.py serve    <project>         buka preview interaktif (audio + scrubber) di http://localhost:8765
"""
import argparse
import copy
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

SKILL = os.path.dirname(HERE)
SR = 48000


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
    f = subprocess.run(["fc-list"], capture_output=True, text=True).stdout if shutil.which("fc-list") else ""
    row("Inter" in f, "font Inter terpasang", "pasang Inter (rsms.me/inter) atau set meta.font; tanpa itu dipakai font sistem")
    f2 = subprocess.run(["ffmpeg", "-filters"], capture_output=True, text=True).stdout if shutil.which("ffmpeg") else ""
    row(all(x in f2 for x in ("loudnorm", "sidechaincompress", "silencedetect")), "filter ffmpeg (loudnorm, sidechaincompress, silencedetect)")
    say("siap ✓" if ok else "ada yang kurang ✗")
    sys.exit(0 if ok else 1)


# ----------------------------------------------------------------- init
def cmd_init(a):
    p = a.project
    os.makedirs(os.path.join(p, "assets"), exist_ok=True)
    os.makedirs(os.path.join(p, "audio"), exist_ok=True)
    f = os.path.join(p, "storyboard.json")
    if os.path.exists(f):
        sys.exit(f"{f} sudah ada")
    demo = json.load(open(os.path.join(SKILL, "examples", "demo", "storyboard.json"), encoding="utf-8"))
    sb = {"meta": demo["meta"], "scenes": demo["scenes"][:2]}
    json.dump(sb, open(f, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    say(f"proyek dibuat di {p}  — edit storyboard.json lalu jalankan: build.py all {p}")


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


# ----------------------------------------------------------------- audio + timeline
def cmd_audio(a):
    sb = cmd_validate(a, quiet=True)
    b = paths(a.project)
    meta = sb["meta"]
    fps = meta.get("fps", 30)
    P = {"lead": 0.5, "tail": 0.7, "cueLead": 0.12}
    P.update(meta.get("pacing", {}))
    cfg = dict(meta.get("tts", {}))
    cfg.setdefault("provider", "edge")
    if a.provider:
        cfg["provider"] = a.provider
    say(f"TTS: provider={cfg['provider']} voice={cfg.get('voice','-')} fps={fps}")

    t, out, finals, report = 0.0, [], [], []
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
        raw = sp["lead"] + adur + sp["tail"]
        if sc.get("hold"):
            raw = max(raw, sc["hold"])
        frames = math.ceil(raw * fps - 1e-9)
        dur = frames / fps
        S = copy.deepcopy(sc)
        S.pop("narration", None)
        S.update(start=round(t, 6), duration=round(dur, 6), frames=frames, lead=sp["lead"], audioDur=round(adur, 4),
                 words=[{"w": w["w"], "s": round(w["s"] + sp["lead"], 4), "e": round(w["e"] + sp["lead"], 4)} for w in words],
                 timing=timing)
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
                    span = adur * 0.85 if adur else 2.0
                    it["at"] = round(sp["lead"] + span * (j + 0.5) / max(1, len(its)), 3)
        if S["layout"] == "compare":
            for k, f in (("left", 0.12), ("right", 0.55)):
                if "at" not in S.get(k, {}):
                    S.setdefault(k, {})["at"] = round(sp["lead"] + adur * f, 3)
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
        report.append((sc["id"], t, dur, adur, timing, len(tokens)))
        t += dur

    total = round(t, 6)
    # concat tanpa re-encode -> durasi = jumlah persis
    lst = os.path.join(b, "concat.txt")
    open(lst, "w").write("".join(f"file '{os.path.abspath(x)}'\n" for x in finals))
    voice = os.path.join(b, "voice.wav")
    sh(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", voice])
    vd = TTS.duration(voice)
    if abs(vd - total) > 1 / fps:
        sys.exit(f"BUG sinkronisasi: voice.wav {vd:.3f}s ≠ total timeline {total:.3f}s")

    # mix musik (opsional, auto-ducking) + loudness → AAC
    final_a = os.path.join(b, "audio_final.m4a")
    af = "loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000"
    if meta.get("music"):
        mv = float(meta.get("musicVolume", 0.14))
        fade = f"afade=t=in:d=2,afade=t=out:st={max(0,total-3):.3f}:d=3"
        cmd = ["ffmpeg", "-y", "-v", "error", "-i", voice, "-stream_loop", "-1", "-i", os.path.join(a.project, meta["music"]),
               "-filter_complex",
               f"[0:a]asplit=2[v][sc];[1:a]volume={mv},{fade}[m];[m][sc]sidechaincompress=threshold=0.04:ratio=10:attack=30:release=500[d];"
               f"[v][d]amix=inputs=2:duration=first:normalize=0,{af}[a]",
               "-map", "[a]", "-t", f"{total:.6f}", "-c:a", "aac", "-b:a", "192k", final_a]
    else:
        cmd = ["ffmpeg", "-y", "-v", "error", "-i", voice, "-af", af, "-t", f"{total:.6f}", "-c:a", "aac", "-b:a", "192k", final_a]
    sh(cmd)

    tl = {"meta": {k: meta.get(k) for k in ("title", "lang", "theme", "accent", "accent2", "logo", "brand", "captions", "font")},
          "fps": fps, "width": 1920, "height": 1080, "total": total, "frames": sum(s["frames"] for s in out),
          "previewAudio": "build/audio_final.m4a", "scenes": out}
    json.dump(tl, open(os.path.join(b, "timeline.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    say(f"\n{'scene':<14}{'mulai':>8}{'durasi':>8}{'suara':>8}  timing")
    for sid, st, d, ad, tm, n in report:
        say(f"{sid:<14}{st:>8.2f}{d:>8.2f}{ad:>8.2f}  {tm if n else 'tanpa narasi'}")
    m, s = divmod(total, 60)
    say(f"\naudio OK — total {int(m)}:{s:05.2f} ({tl['frames']} frame @ {fps}fps), voice.wav = timeline ±0")
    return tl


# ----------------------------------------------------------------- node render
def node(args):
    r = subprocess.run(["node", os.path.join(HERE, "render.mjs")] + args)
    if r.returncode:
        sys.exit(r.returncode)


def need_timeline(a):
    if not os.path.exists(os.path.join(a.project, "build", "timeline.json")):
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
    for k in range(0, len(files), 6):
        chunk = files[k:k + 6]
        cmd = ["ffmpeg", "-y", "-v", "error"]
        for f in chunk:
            cmd += ["-i", os.path.join(d, f)]
        if len(chunk) == 1:
            fc = "[0:v]scale=640:360[o]"
        else:
            fc = "".join(f"[{i}:v]scale=640:360[v{i}];" for i in range(len(chunk)))
            fc += "".join(f"[v{i}]" for i in range(len(chunk))) + f"xstack=inputs={len(chunk)}:layout="
            fc += "|".join(f"{(i % 3) * 646}_{(i // 3) * 366}" for i in range(len(chunk))) + ":fill=white[o]"
        out = os.path.join(d, f"sheet_{k // 6 + 1}.png")
        sh(cmd + ["-filter_complex", fc, "-map", "[o]", "-frames:v", "1", out])
        say("contact sheet →", out, "(" + ", ".join(f[4:-4] for f in chunk) + ")")


def cmd_render(a, preview=False):
    need_timeline(a)
    b = paths(a.project)
    tl = json.load(open(os.path.join(b, "timeline.json")))
    silent = os.path.join(b, "video_preview.mp4" if preview else "video.mp4")
    args = ["render", a.project, "--out", silent, "--workers", str(a.workers)]
    if preview:
        args.append("--preview")
    if a.png:
        args.append("--png")
    node(args)
    slug = "".join(c if c.isalnum() else "-" for c in (tl["meta"].get("title") or "video").lower()).strip("-")[:48] or "video"
    final = os.path.join(a.project, "out", ("preview" if preview else slug) + ".mp4")
    sh(["ffmpeg", "-y", "-v", "error", "-i", silent, "-i", os.path.join(b, "audio_final.m4a"), "-map", "0:v", "-map", "1:a",
        "-c:v", "copy", "-c:a", "copy", "-t", f"{tl['total']:.6f}", "-movflags", "+faststart", final])
    say(f"\nselesai → {final}")
    if not preview:
        subprocess.run([sys.executable, os.path.join(HERE, "verify.py"), a.project, final])
    return final


def cmd_all(a):
    cmd_validate(a)
    cmd_audio(a)
    if not a.skip_lint:
        cmd_lint(a)
    cmd_render(a)


def cmd_serve(a):
    need_timeline(a)
    node(["serve", a.project])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["doctor", "init", "validate", "audio", "lint", "stills", "preview", "render", "all", "serve"])
    ap.add_argument("project")
    ap.add_argument("--provider", help="override meta.tts.provider (edge|files|espeak|mock)")
    ap.add_argument("--workers", type=int, default=min(4, os.cpu_count() or 2))
    ap.add_argument("--png", action="store_true", help="frame PNG (lossless, lebih lambat)")
    ap.add_argument("--skip-lint", action="store_true")
    a = ap.parse_args()
    a.project = os.path.abspath(a.project)
    {"doctor": cmd_doctor, "init": cmd_init, "validate": cmd_validate, "audio": cmd_audio, "lint": cmd_lint, "stills": cmd_stills,
     "preview": lambda x: cmd_render(x, True), "render": cmd_render, "all": cmd_all, "serve": cmd_serve}[a.cmd](a)


if __name__ == "__main__":
    main()
