#!/usr/bin/env python3
"""stress.py <outdir> [portrait|landscape] — uji ketahanan layout (self-test skill).

Membuat 6 proyek (landscape/portrait × tanpa subtitle / per frasa / per kata) berisi SEMUA layout dengan
SEMUA jumlah item dan teks TEPAT di batas maksimum validate, plus kasus ekstrem
(URL panjang, kata sangat panjang, angka rupiah besar). Lalu: validate → audio (mock) → lint.
Skill dianggap sehat bila semua proyek lint OK. Proyek dijalankan paralel. Jalankan setelah mengubah theme.css/runtime.js.
"""
import json
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import storyboard as SB  # noqa: E402

WORDS = ("pengembangan berkelanjutan memperhitungkan keseluruhan infrastruktur kolaborasi transformasi digital "
         "pelanggan produktivitas efisiensi otomatisasi pemasaran penjualan strategi pertumbuhan kualitas layanan "
         "pengalaman pengguna keamanan data analisis laporan keuangan UMKM ROI KPI").split()


def fill(n, seed=0, hl=False, maxw=99):
    """Teks sepanjang mungkin ≤ n karakter (termasuk tanda *sorot*), kata ≤ maxw huruf."""
    out, i = [], seed
    words = [w for w in WORDS if len(w) <= maxw]
    while True:
        w = words[i % len(words)]
        cand = " ".join(out + [w])
        extra = 2 if hl else 0
        if len(cand) + extra > n:
            if not out:
                out.append(w[:n])
            break
        out.append(w)
        i += 1
    if hl and len(out) > 1:
        out[1] = f"*{out[1]}*"
    s = " ".join(out)
    return s[0].upper() + s[1:]


def scenes_for(fmt, caps=False):
    P = fmt == "portrait"
    nmax = 4 if (P and caps) else 5
    hd = lambda lay: 52 if P else SB.HEADLINE_MAX[lay]
    S, k = [], [0]

    def add(layout, narr_cues, **kw):
        k[0] += 1
        narration = "Mulai. " + " ".join(f"[[{c}]] bagian {c} dijelaskan." for c in narr_cues) + " Selesai."
        S.append({"id": f"x{k[0]:02d}-{layout}", "layout": layout, "chapter": fill(20, k[0]), "narration": narration, **kw})

    title_max = 40 if P else 44
    add("title", ["sub"], eyebrow=fill(24), title=fill(title_max, 1, hl=True), subtitle=fill(90 if P else 110, 2), subtitleCue="sub", icon="rocket")
    add("section", ["sub"], number=3, eyebrow=fill(20), title=fill(40, 3, hl=True), subtitle=fill(90 if P else 110, 4), subtitleCue="sub")
    for n in range(2, nmax):
        cues = [chr(97 + i) for i in range(n)]
        add("bullets", cues, headline=fill(hd("bullets"), n, hl=True), lede=fill(110 if P else 130, n),
            items=[{"icon": "check", "title": fill(34, i), "text": fill(56 if P and n == 4 else 80, i + 5), "cue": c} for i, c in enumerate(cues)])
        tm, xm = (34, 56 if n == 4 else 90) if P else SB.BY_N["steps"][n]
        wm = SB.WORD_MAX["steps"].get(n, 99) if not P else 99
        add("steps", cues, headline=fill(hd("steps"), n, hl=True),
            items=[{"title": fill(tm, i, maxw=wm), "text": fill(xm, i + 3), "cue": c} for i, c in enumerate(cues)])
    for n in range(3, (min(nmax, 5) if P else 6)):
        cues = [chr(97 + i) for i in range(n)]
        tm, xm = (34, 90) if P else SB.BY_N["timeline"][n]
        wm = SB.WORD_MAX["timeline"].get(n, 99) if not P else 99
        add("timeline", cues, headline=fill(hd("timeline"), n, hl=True),
            items=[{"label": ["Januari 2026", "Minggu ke-12", "Tahap akhir", "Q4 2027", "Setelahnya"][i], "title": fill(tm, i, maxw=wm), "text": fill(xm, i + 2), "cue": c} for i, c in enumerate(cues)])
    for n in range(1, 4):
        cues = [chr(97 + i) for i in range(n)]
        vm = 8 if P else SB.VALUE_MAX[n]
        # angka terpanjang yang masih lolos validate (dengan pemisah ribuan & awalan)
        items = []
        for i, c in enumerate(cues):
            v, pre = 9, "Rp" if i == 0 else ""
            while len(SB.shown_value({"value": v * 10 + 9, "prefix": pre})) <= vm:
                v = v * 10 + 9
            items.append({"value": v, "prefix": pre, "label": fill(40, i), "cue": c})
        add("stats", cues, headline=fill(hd("stats"), n, hl=True), items=items)
    for n in (2, 5 if P and caps else 6):
        cues = [chr(97 + i) for i in range(n)]
        add("bars", cues, headline=fill(hd("bars"), n, hl=True),
            items=[{"label": fill(20, i), "value": 100 - i * 9, "suffix": "%", "cue": c} for i, c in enumerate(cues)])
    pts = 3 if P else 4
    add("compare", ["l", "r"], headline=fill(hd("compare"), 1, hl=True),
        left={"title": fill(28, 1), "points": [fill(36 if P and caps else 60, i) for i in range(pts)], "cue": "l"},
        right={"title": fill(28, 2), "points": [fill(36 if P and caps else 60, i + 4) for i in range(pts)], "cue": "r"})
    nsp = 3 if P else 4
    cues = [chr(97 + i) for i in range(nsp)]
    add("split", cues + ["v"], headline=fill(hd("split"), 2, hl=True), lede=fill(110 if P else 130, 3),
        items=[{"icon": "check", "text": fill(70, i), "cue": c} for i, c in enumerate(cues)],
        visual={"type": "icon", "icon": "rocket", "icons": ["clock", "target", "chart", "users"], "cue": "v"})
    add("split", ["a", "v"], headline=fill(hd("split"), 4, hl=True), items=[{"icon": "code", "text": fill(70, 1), "cue": "a"}],
        visual={"type": "code", "lines": [("x" * 30 + f'"{i}",')[:34] for i in range(9)], "cue": "v"})
    add("split", ["a", "v"], headline=fill(hd("split"), 5), lede=fill(80, 1), items=[{"icon": "image", "text": fill(70, 2), "cue": "a"}],
        visual={"type": "image", "src": "assets/test.jpg", "cue": "v"})
    add("split", ["a", "v", "b"], headline=fill(hd("split"), 6, hl=True), lede=fill(80, 2),
        items=[{"icon": "globe", "text": fill(70, 3), "cue": "a"}],
        visual={"type": "phone", "src": "assets/screen.png", "badge": "Tersambung ke server", "badgeCue": "b", "cue": "v"})
    add("quote", ["t", "au"], text=fill(110 if P else 140, 6, hl=True), textCue="t", author=fill(30, 2), authorCue="au")
    add("outro", ["a", "b", "c"], title=fill(title_max, 7, hl=True), subtitle=fill(90 if P else 110, 8), icon="bookmark",
        items=[{"icon": "check", "text": fill(28, i), "cue": c} for i, c in enumerate("abc")])
    # teks kinetik di batas maksimum, dengan & tanpa ikon
    kmax = 32 if P else 40
    kw = 15 if P else 24
    add("kinetic", list("abcd"), items=[{"text": fill(kmax, i * 3, hl=True, maxw=kw), "cue": c, **({"icon": "zap"} if i % 2 else {})} for i, c in enumerate("abcd")])
    add("kinetic", ["a", "b"], items=[{"text": "*Stop!*", "cue": "a"}, {"text": ("Memperhitungkan *pengembangannya*" if P else "Pertanggungjawabannya *bagaimana?*")[:kmax], "cue": "b"}])
    # morph dari tiap jenis sumber ke tiap jenis tujuan
    add("bullets", ["a", "b"], headline="Sumber *morph*", items=[{"icon": "zap", "title": "Satu", "cue": "a"}, {"icon": "users", "title": "Dua", "cue": "b"}])
    add("split", ["v"], transition={"type": "morph", "from": 1}, headline="Tujuan *ikon*", visual={"type": "icon", "icon": "zap", "icons": ["clock"], "cue": "v"})
    add("split", ["v"], transition="morph", headline="Tujuan *HP*", visual={"type": "phone", "src": "assets/screen.png", "cue": "v"})
    add("title", ["s"], transition="morph", title="Tujuan *judul*", subtitle="Selesai", subtitleCue="s", icon="users")
    # demo aplikasi: teks maksimum, semua aksi, kedua perangkat
    dm = lambda n, m: [fill(m, i) for i in range(n)]
    tx = dm(5, 34 if P else 40)
    add("demo", list("abcde"), headline=fill(44, 2, hl=True), device="phone", screens=[{"src": "assets/screen.png"}, {"src": "assets/long.png"}],
        items=[{"do": "zoom", "target": [100, 300, 500, 300], "text": tx[0], "cue": "a"}, {"do": "tap", "target": [60, 2000, 960, 140], "go": 2, "text": tx[1], "cue": "b"},
               {"do": "scroll", "to": 1500, "text": tx[2], "cue": "c"}, {"do": "tap", "target": [900, 1600, 120, 120], "text": tx[3], "cue": "d"}, {"do": "show", "go": 1, "cue": "e"}])
    add("demo", list("abc"), headline=fill(44 if P else 36, 5, hl=True), eyebrow=fill(20), device="browser", url="contoh.co.id/pengaturan/bayar1", screens=[{"src": "assets/web.png"}, {"src": "assets/web.png"}],
        items=[{"do": "tap", "target": [1500, 40, 300, 90], "go": 2, "text": tx[0], "cue": "a"}, {"do": "zoom", "target": [200, 400, 600, 300], "text": tx[1], "cue": "b"}, {"do": "tap", "target": [0, 900, 200, 100], "text": tx[2], "cue": "c"}])
    # grafik garis & donat di batas maksimum
    for n in ((3, 5, 6) if P else (3, 6, 8)):
        cues = [chr(97 + i) for i in range(n)]
        lm, vm = ((6 if n > 5 else 7 if n > 4 else 9), (6 if n > 5 else 7 if n > 4 else 9)) if P else ((10 if n > 6 else 14), 10)
        zig = [9, 4, 7, 1, 8, 3, 9, 2]
        add("line", cues, headline=fill(hd("line"), n, hl=True), items=[{"label": {6: "Mei 26", 7: "Minggu4", 9: "September", 10: "Yogyakarta", 14: "Kuartal IV 26"}[lm], "value": zig[i] * 10 ** max(0, len("9" * (vm - 2 - (vm - 2) // 4)) - 1), "prefix": "Rp"[:2 if vm > 6 else 0], "cue": c} for i, c in enumerate(cues)])
    for n in (2, 5):
        cues = [chr(97 + i) for i in range(n)]
        add("donut", cues, headline=fill(44, n, hl=True), prefix="Rp", center={"value": "1.250jt", "label": fill(14, 3)}, items=[{"label": fill(20, i), "value": 1250000 - i * 200000, "cue": c} for i, c in enumerate(cues)])
    # klip video: teks maksimum di atas video, dan klip di dalam panel
    add("clip", list("abc"), clip={"src": "assets/clip.mp4", "loop": True}, headline=fill(44, 1, hl=True), lede=fill(60, 2), items=[{"icon": "check", "text": fill(28, i), "cue": c} for i, c in enumerate("abc")])
    add("clip", ["a"], position="top", clip={"src": "assets/clip.mp4", "loop": True, "fit": "contain"}, headline=fill(44, 5), items=[{"text": fill(28, 1), "cue": "a"}])
    add("split", cues[:2] + ["v"], headline=fill(hd("split"), 3, hl=True), lede=fill(80, 4), items=[{"text": fill(70, i), "cue": c} for i, c in enumerate(cues[:2])], visual={"type": "clip", "src": "assets/clip.mp4", "loop": True, "cue": "v"})
    # coretan pada judul, kartu, dan kutipan
    add("title", ["a", "b"], title="Harga *lama* Rp150.000", subtitle="Sekarang hanya Rp99.000 untuk semua orang", marks=[{"type": "strike", "text": "Rp150.000", "cue": "a"}, {"type": "circle", "text": "Rp99.000", "cue": "b"}])
    add("bullets", ["a", "b"], headline="Yang paling *penting* dulu", items=[{"icon": "check", "title": "Gratis ongkir", "text": "Berlaku untuk seluruh pulau Jawa", "cue": "a"}, {"icon": "zap", "title": "Sampai besok", "text": "Pesan sebelum jam dua siang", "cue": "b"}],
        marks=[{"type": "circle", "text": "penting"}, {"type": "highlight", "text": "seluruh pulau Jawa"}, {"type": "underline", "text": "Sampai besok"}])
    add("quote", ["t"], text="Dulu saya *rugi* terus, sekarang untung setiap bulan tanpa pusing", textCue="t", marks=[{"type": "circle", "text": "untung"}, {"type": "highlight", "text": "tanpa pusing"}])
    # semua jenis transisi eksplisit
    for ty in ("slide", "wipe", "zoom", "fade", "none"):
        add("stats", ["a", "b"], transition=ty, headline=f"Transisi *{ty}*", items=[{"value": 10, "label": "Satu", "cue": "a"}, {"value": 20, "label": "Dua", "cue": "b"}])
    # kasus ekstrem: token panjang tanpa spasi
    add("bullets", ["a", "b"], headline="Kunjungi *tokokami*", lede="www.tokokuenakbangetmurahsekali.co.id",
        items=[{"icon": "link", "title": "Pertanggungjawabannya", "text": "Hubungi https://contoh.co.id/promo-akhir-tahun", "cue": "a"},
               {"icon": "dollar", "title": "Rp1.250.000", "text": "Diskon 17,5% untuk ROI & KPI terbaik", "cue": "b"}])
    return S


def run(job):
    out, fmt, caps = job
    build = os.path.join(HERE, "build.py")
    p = os.path.join(out, f"{fmt}{'-' + caps if caps else ''}")
    shutil.rmtree(p, ignore_errors=True)
    os.makedirs(os.path.join(p, "assets"))
    shutil.copy(os.path.join(HERE, "..", "examples", "demo", "assets", "logo.svg"), os.path.join(p, "assets", "logo.svg"))
    for size, name in (("1600x1200", "test.jpg"), ("1080x2280", "screen.png"), ("1080x4200", "long.png"), ("1920x1080", "web.png")):
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"testsrc2=s={size}", "-frames:v", "1", os.path.join(p, "assets", name)], check=True)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=1280x720:r=30:d=1", "-pix_fmt", "yuv420p", os.path.join(p, "assets", "clip.mp4")], check=True)
    sb = {"meta": {"title": f"stress {fmt}", "format": fmt, "captions": bool(caps), "theme": "dark", "logo": "assets/logo.svg",
                   "fps": 30, "tts": {"provider": "mock"}, **({"captionStyle": caps} if caps else {})}, "scenes": scenes_for(fmt, bool(caps))}
    json.dump(sb, open(os.path.join(p, "storyboard.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    log = []
    for cmd in ("validate", "audio", "lint"):
        r = subprocess.run([sys.executable, build, cmd, p], capture_output=True, text=True)
        tail = (r.stdout + r.stderr).strip().splitlines()
        issues = [ln for ln in tail if ln.strip().startswith(("✗", "⚠")) and not any(k in ln for k in ("] read:", "] still:"))]  # suara mock + teks maksimum: waktu baca tidak bermakna
        if r.returncode or (cmd == "lint" and issues):
            log += [f"\n[{fmt} {caps or 'tanpa subtitle'}] {cmd}:"] + (issues or tail[-8:])
        if r.returncode:
            return fmt, caps, False, len(sb["scenes"]), log
    return fmt, caps, True, len(sb["scenes"]), log


def main():
    out = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "stress")
    jobs = [(out, f, c) for f in ("landscape", "portrait") if f in (sys.argv[2:] or [f]) for c in (None, "phrase", "word")]
    with ThreadPoolExecutor(max(1, min(3, (os.cpu_count() or 2) - 1))) as ex:
        results = list(ex.map(run, jobs))
    for x in results:
        if x[4]:
            print("\n".join(x[4]))
    print("\nRINGKASAN STRESS TEST")
    for fmt, caps, ok, n, _ in results:
        print(f"  {'✓' if ok else '✗'} {fmt:<9} {('subtitle ' + caps) if caps else 'tanpa subtitle':<16} {n} scene")
    sys.exit(0 if all(r[2] for r in results) else 1)


if __name__ == "__main__":
    main()
