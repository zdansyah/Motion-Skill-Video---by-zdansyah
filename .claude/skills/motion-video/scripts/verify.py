#!/usr/bin/env python3
"""verify.py <project> [video.mp4]  — audit hasil akhir. Exit 1 bila ada yang tidak lolos.

Cek:
  1. resolusi sesuai format (1920x1080 landscape / 1080x1920 portrait), fps, jumlah frame = timeline
  2. durasi audio == durasi video (selisih < 1 frame)
  3. SYNC AUDIT: onset & akhir suara tiap scene di voice.wav vs jadwal timeline (waktu yang dipakai animasi)
  4. hening di lead-in tiap scene (tidak ada suara bocor dari scene sebelumnya)
  6. frame pertama tidak kosong (frame itu jadi thumbnail)
  5. loudness akhir (target ≈ -16 LUFS, true peak ≤ -1 dBTP)
"""
import array
import glob
import json
import os
import re
import subprocess
import sys

project = os.path.abspath(sys.argv[1])
video = sys.argv[2] if len(sys.argv) > 2 else None
if not video:
    c = [f for f in glob.glob(os.path.join(project, "out", "*.mp4")) if not f.endswith("preview.mp4")]
    video = c[0] if c else None
tl = json.load(open(os.path.join(project, "build", "timeline.json")))
fps, total = tl["fps"], tl["total"]
ok = True


def res(good, label, detail=""):
    global ok
    ok &= bool(good)
    print(f"  {'✓' if good else '✗'} {label}{(' — ' + detail) if detail else ''}")


def probe(path, stream, entries):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", stream, "-show_entries", "stream=" + entries,
                        "-of", "json", path], capture_output=True, text=True)
    return json.loads(r.stdout)["streams"][0]


print("VERIFIKASI")
if video and os.path.exists(video):
    v = probe(video, "v:0", "width,height,r_frame_rate,nb_frames,duration,codec_name")
    a = probe(video, "a:0", "duration,codec_name,sample_rate")
    num, den = map(int, v["r_frame_rate"].split("/"))
    full = (tl.get("width", 1920), tl.get("height", 1080))
    want = (full[0] // 2, full[1] // 2) if os.path.basename(video).startswith("preview") else full
    res((v["width"], v["height"]) == want, f"resolusi {tl.get('format') or 'landscape'} {want[0]}x{want[1]}", f"{v['width']}x{v['height']}")
    res(abs(num / den - fps) < 0.01, f"fps {fps}", f"{num/den:.3f}")
    nb = int(v.get("nb_frames") or round(float(v["duration"]) * fps))
    res(nb == tl["frames"], "jumlah frame = timeline", f"{nb} vs {tl['frames']}")
    dv, da = float(v["duration"]), float(a["duration"])
    res(abs(dv - da) <= 1 / fps + 0.02, "durasi video = durasi audio", f"video {dv:.3f}s, audio {da:.3f}s, selisih {abs(dv-da)*1000:.0f} ms")
    res(abs(dv - total) <= 1 / fps + 0.02, "durasi = total timeline", f"{total:.3f}s")
    # frame pertama: bagian piksel yang jelas berbeda dari warna latar (progress bar di tepi tidak dihitung)
    g = subprocess.run(["ffmpeg", "-v", "error", "-i", video, "-frames:v", "1", "-vf", "crop=iw*0.9:ih*0.9,scale=160:-2,format=gray", "-f", "rawvideo", "-"], capture_output=True).stdout
    bg = max(set(g), key=g.count) if g else 0
    fill = 100 * sum(abs(x - bg) > 40 for x in g) / max(1, len(g))
    res(fill >= 0.8, "frame pertama berisi (thumbnail)", f"{fill:.1f}% layar terisi")
else:
    print("  (video final tidak ditemukan — hanya audit audio)")

# ---- sync audit pada voice.wav (sebelum musik)
voice = os.path.join(project, "build", "voice.wav")
raw = subprocess.run(["ffmpeg", "-v", "error", "-i", voice, "-f", "s16le", "-ac", "1", "-ar", "16000", "-"], capture_output=True).stdout
pcm = array.array("h")
pcm.frombytes(raw[: len(raw) // 2 * 2])
W = 160  # 10 ms
rms = []
for i in range(0, len(pcm) - W, W):
    blk = pcm[i:i + W]
    rms.append((sum(x * x for x in blk) / W) ** 0.5)
peak = max(rms) or 1
thr = max(60.0, peak * 0.03)
dt = W / 16000
worst_on, worst_off, leaks, bad = 0.0, 0.0, [], []
for sc in tl["scenes"]:
    if not sc.get("words"):
        continue
    a0, a1 = int(sc["start"] / dt), int((sc["start"] + sc["duration"]) / dt)
    seg = rms[a0:a1]
    idx = [i for i, x in enumerate(seg) if x > thr]
    if not idx:
        bad.append(f"[{sc['id']}] tidak ada suara terdeteksi")
        continue
    on, off = idx[0] * dt, (idx[-1] + 1) * dt
    exp_on, exp_off = sc["words"][0]["s"], sc["words"][-1]["e"]
    if sc.get("timing", "").startswith("klip"):
        continue  # suara asli video: ada suara latar, dan gambar+suara diambil dari potongan yang sama
    # suara nyata boleh mulai sedikit lebih awal/lambat dari estimasi kata pertama (napas/attack), toleransi 0.30 s
    d_on, d_off = on - exp_on, off - exp_off
    worst_on, worst_off = max(worst_on, abs(d_on)), max(worst_off, abs(d_off))
    if abs(d_on) > 0.30:
        bad.append(f"[{sc['id']}] onset suara {on:.2f}s vs jadwal {exp_on:.2f}s (Δ{d_on:+.2f})")
    if abs(d_off) > 0.45 and sc.get("timing", "").startswith(("boundaries", "synthetic")):
        bad.append(f"[{sc['id']}] akhir suara {off:.2f}s vs jadwal {exp_off:.2f}s (Δ{d_off:+.2f})")
    if on < sc["lead"] - 0.08:
        leaks.append(f"[{sc['id']}] suara mulai {on:.2f}s < lead {sc['lead']:.2f}s")
res(not bad, f"SYNC AUDIT {len(tl['scenes'])} scene: onset suara = jadwal animasi",
    f"deviasi terburuk onset {worst_on*1000:.0f} ms, akhir {worst_off*1000:.0f} ms")
for b in bad:
    print("      ", b)
res(not leaks, "lead-in tiap scene hening (tidak ada suara bocor)")
for b in leaks:
    print("      ", b)
timings = {}
for sc in tl["scenes"]:
    k = (sc.get("timing") or "-").split()[0]
    timings[k] = timings.get(k, 0) + 1
print("    sumber timing kata:", ", ".join(f"{k}×{n}" for k, n in timings.items()))

# ---- timing budget (targetDuration)
tg = [sc for sc in tl["scenes"] if sc.get("target")]
if tg or tl["meta"].get("targetDuration"):
    badt = [f"[{sc['id']}] durasi {sc['duration']:.3f}s ≠ target {sc['target']}s" for sc in tg if abs(sc["duration"] - sc["target"]) > 1 / fps + 1e-6]
    res(not badt, f"TIMING BUDGET {len(tg)} scene ber-target: durasi = targetDuration (exact ke frame)")
    for x in badt:
        print("      ", x)
    fast = [f"[{sc['id']}] {sc['speed']:.2f}×" for sc in tg if sc.get("speed", 1) > 1.15]
    if fast:
        print("       ⚠ suara dipercepat >1.15×:", ", ".join(fast), "(pertimbangkan memangkas narasi)")
    mt = tl["meta"].get("targetDuration")
    if mt:
        res(abs(total - mt) <= max(0.1, 0.01 * mt), "total video = target video", f"{total:.2f}s vs {mt}s")

# ---- loudness
if video and os.path.exists(video):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", video, "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True)
    I = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)
    P = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", r.stderr)
    if I:
        lufs, tp = float(I[-1]), float(P[-1]) if P else -99
        res(-19 <= lufs <= -13, "loudness", f"{lufs:.1f} LUFS (target -16), true peak {tp:.1f} dBFS")
        res(tp <= -0.5, "tidak clipping")
print("HASIL:", "LOLOS ✓" if ok else "ADA MASALAH ✗")
sys.exit(0 if ok else 1)
