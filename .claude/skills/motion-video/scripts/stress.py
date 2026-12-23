#!/usr/bin/env python3
"""stress.py <outdir> — uji ketahanan layout (self-test skill).

Membuat 4 proyek (landscape/portrait × tanpa/dengan subtitle) berisi SEMUA layout dengan
SEMUA jumlah item dan teks TEPAT di batas maksimum validate, plus kasus ekstrem
(URL panjang, kata sangat panjang, angka rupiah besar). Lalu: validate → audio (mock) → lint.
Skill dianggap sehat bila keempat proyek lint OK. Jalankan setelah mengubah theme.css/runtime.js.
"""
import json
import os
import shutil
import subprocess
import sys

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
            items=[{"icon": "check", "title": fill(34, i), "text": fill(80, i + 5), "cue": c} for i, c in enumerate(cues)])
        tm, xm = (34, 90) if P else SB.BY_N["steps"][n]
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
    for n in (2, 6):
        cues = [chr(97 + i) for i in range(n)]
        add("bars", cues, headline=fill(hd("bars"), n, hl=True),
            items=[{"label": fill(20, i), "value": 100 - i * 9, "suffix": "%", "cue": c} for i, c in enumerate(cues)])
    pts = 3 if P else 4
    add("compare", ["l", "r"], headline=fill(hd("compare"), 1, hl=True),
        left={"title": fill(28, 1), "points": [fill(44 if P and caps else 60, i) for i in range(pts)], "cue": "l"},
        right={"title": fill(28, 2), "points": [fill(44 if P and caps else 60, i + 4) for i in range(pts)], "cue": "r"})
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
    # ---- layout bercerita ----
    src = fill(44 if P else 80, 3)
    ln = 28 if P else 24
    add("statement", ["a", "b", "c"], tone="accent", eyebrow=fill(20), icon="bulb",
        lines=[{"text": fill(ln, i * 3 + 1, hl=i == 1, maxw=14), "cue": c} for i, c in enumerate("abc")])
    add("statement", ["a"], lines=[{"text": fill(ln, 5, maxw=14), "cue": "a"}])
    add("bignum", ["v", "l", "c"], eyebrow=fill(20), value=987654321 if not P else 9876543, valueCue="v", label=fill(70 if P else 90, 2, hl=True), labelCue="l",
        short=fill(26, 1), compare={"value": 1234567, "label": fill(26, 3), "cue": "c"}, source=src)
    add("bignum", ["v"], value=87, suffix="%", valueCue="v", label=fill(40, 2), source=False)
    for n in ((3, 7) if P else (3, 8, 12)):
        cs = [chr(97 + i) for i in range(n)]
        add("chart", cs, headline=fill(hd("chart"), n, hl=True), suffix=" jt", decimals=1, source=src, mark="underline" if n == 3 else None,
            points=[{"label": ("Kuartal 2026"[:7 if P or n > 8 else 12]), "value": [12.5, 48.2, 31, 95.4, 20, 77, 88.8, 64, 99.9, 120, 80, 144][i], "cue": c} for i, c in enumerate(cs)])
        if S[-1]["mark"] is None:
            del S[-1]["mark"]
        else:
            S[-1]["headline"] = "Penjualan naik *berkelanjutan* setiap kuartal"
    for t, v in ((3, 1), (10, 7), (20 if P else 24, 20 if P else 23)):
        add("pictogram", ["v"], headline=fill(hd("pictogram"), t, hl=True), total=t, value=v, icon="user", valueCue="v", label=fill(60, 4), source=src)
    for n in range(2, (5 if P and caps else 6)):
        cs = [chr(97 + i) for i in range(n)]
        tm, xm = SB.BY_N["flow"][n] if not P else (34, 90)
        wm = SB.WORD_MAX["flow"].get(n, 99) if not P else 99
        if P and n > 4:
            continue
        add("flow", cs, headline=fill(hd("flow"), n, hl=True), source=src if n < 4 else None,
            items=[{"icon": ["cart", "wallet", "cpu", "mail", "check"][i], "title": fill(tm, i, maxw=wm), "text": fill(xm, i + 4), "cue": c} for i, c in enumerate(cs)])
    add("evidence", ["d", "m"], eyebrow=fill(20), headline="Riset: *produktivitas* tim naik", mark="marker", lede=fill(110 if P else 130, 2),
        doc={"publisher": fill(26, 1), "date": "12 Desember 2026", "title": fill(70, 3), "cue": "d", "markCue": "m",
             "excerpt": fill(60, 2) + " *" + fill(60, 7) + "* " + fill(46, 9)})
    boxes = [(0, 0, .3, .12), (.55, .3, .4, .2), (.1, .7, .5, .25), (.7, .85, .3, .15)]
    for frame, img in (("browser", "test.jpg"), ("phone", "screen.png"), ("none", "test.jpg")):
        k2 = 3 if P else 4
        cs = [chr(97 + i) for i in range(k2)]
        add("demo", cs + ["w"], headline=fill(hd("demo"), 3, hl=True), frame=frame, src="assets/" + img, url="https://www.contoh-toko.co.id/ab", wideCue="w",
            steps=[{"label": fill(48 if P else 42, i), "x": b[0], "y": b[1], "w": b[2], "h": b[3], "cue": c} for i, (c, b) in enumerate(zip(cs, boxes))])
    add("reveal", ["a"], headline=fill(hd("reveal"), 3, hl=True), before={"src": "assets/test.jpg", "label": fill(24, 1)},
        after={"src": "assets/screen.png", "label": fill(24, 3), "cue": "a"})
    add("split", ["v"], headline=fill(hd("split"), 2), lede=fill(80, 1), visual={"type": "draw", "src": "assets/ilustrasi.svg", "cue": "v"})
    # ---- kata berganti, pencarian, pusat ----
    add("statement", ["a", "x", "b"], lines=[{"text": fill(ln, 2, maxw=14), "cue": "a", "strikeCue": "x"}, {"text": fill(ln, 6, hl=True, maxw=14), "cue": "b"}])
    lm, wm = SB.SWAP_MAX[fmt]
    for n, ic in ((2, False), (5, True)):
        cs = [chr(97 + i) for i in range(n)]
        add("swap", cs, eyebrow=fill(20), before=fill(lm, 1, hl=True), after=fill(lm, 5),
            items=[{"text": fill(wm - (2 if P and ic else 0), i * 2, maxw=wm - 2), "cue": c, **({"icon": "users"} if ic else {})} for i, c in enumerate(cs)])
    for n, m in ((3, 1), (4, 3), (4, [2, 4])):
        add("search", ["q", "r"], headline=fill(hd("search"), n, hl=True), query=fill(22 if P else 34, 1), queryCue="q", resultCue="r", match=m, source=src,
            items=[{"icon": "file", "title": fill(28 if P else 36, i), "text": fill(32 if P else 36, i + 4)} for i in range(n)])
    for n, d in ((3, "in"), (5, "in"), (4, "out")):
        cs = [chr(97 + i) for i in range(n)]
        add("hub", cs, headline=fill(hd("hub"), n, hl=True), dir=d, source=src, hub={"label": fill(18 if P else 26, 2, maxw=11 if P else 16), "icon": "database", **({"logo": True} if n == 4 else {})},
            items=[{"icon": "cart", "title": fill(22 if P else 28, i), "cue": c} for i, c in enumerate(cs)])
    # kasus ekstrem: token panjang tanpa spasi
    add("bullets", ["a", "b"], headline="Kunjungi *tokokami*", lede="www.tokokuenakbangetmurahsekali.co.id",
        items=[{"icon": "link", "title": "Pertanggungjawabannya", "text": "Hubungi https://contoh.co.id/promo-akhir-tahun", "cue": "a"},
               {"icon": "dollar", "title": "Rp1.250.000", "text": "Diskon 17,5% untuk ROI & KPI terbaik", "cue": "b"}])
    return S


def main():
    out = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "stress")
    build = os.path.join(HERE, "build.py")
    demo_logo = os.path.join(HERE, "..", "examples", "demo", "assets", "logo.svg")
    def run(job):
        fmt, caps = job
        p = os.path.join(out, f"{fmt}{'-caps' if caps else ''}")
        shutil.rmtree(p, ignore_errors=True)
        os.makedirs(os.path.join(p, "assets"))
        shutil.copy(demo_logo, os.path.join(p, "assets", "logo.svg"))
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=1600x1200", "-frames:v", "1",
                        os.path.join(p, "assets", "test.jpg")], check=True)
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=1080x2280", "-frames:v", "1",
                        os.path.join(p, "assets", "screen.png")], check=True)
        open(os.path.join(p, "assets", "ilustrasi.svg"), "w").write(
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 300" fill="none" stroke="currentColor" stroke-width="6" stroke-linecap="round" stroke-linejoin="round">'
            '<path d="M20 270H380" stroke="var(--line)"/><rect x="70" y="110" width="150" height="160" rx="8"/><path d="M50 120L145 40L240 120"/>'
            '<rect x="125" y="190" width="42" height="80" fill="var(--accent)"/><path d="M310 270V170"/><circle cx="310" cy="130" r="46"/></svg>')
        sb = {"meta": {"title": f"stress {fmt}", "format": fmt, "captions": caps, "theme": "light" if caps else "dark", "shape": "soft" if caps else "rounded", "logo": "assets/logo.svg",
                       "fps": 30, "tts": {"provider": "mock"}}, "scenes": scenes_for(fmt, caps)}
        # palet dengan warna bidang terpisah (lime terang + tulisan gelap), dan catatan sumber di semua demo
        if caps:
            sb["meta"]["palette"] = {"light": {"bg": "#F6F7F4", "surface": "#FFFFFF", "surface2": "#EEF0EC", "line": "#E2E5DF", "text": "#0D1012", "muted": "#50585E", "accent": "#4A7A00", "fill": "#C6FF32"}}
        for x in sb["scenes"]:
            if x["layout"] == "demo":
                x["source"] = "Contoh catatan sumber yang cukup panjang" if fmt == "portrait" else "Contoh catatan sumber yang panjangnya mendekati batas delapan puluh karakter"
        json.dump(sb, open(os.path.join(p, "storyboard.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        ok = True
        for cmd in ("validate", "audio", "lint"):
            r = subprocess.run([sys.executable, build, cmd, p], capture_output=True, text=True)
            tail = (r.stdout + r.stderr).strip().splitlines()
            issues = [ln for ln in tail if ln.strip().startswith(("✗", "⚠"))]
            if r.returncode or (cmd == "lint" and issues):
                print(f"\n[{fmt}{' +subtitle' if caps else ''}] {cmd}:")
                print("\n".join(issues or tail[-8:]))
            if r.returncode:
                ok = False
                break
        return fmt, caps, ok, len(sb["scenes"])

    from concurrent.futures import ThreadPoolExecutor
    jobs = [(f, c) for f in ("landscape", "portrait") for c in (False, True)]
    with ThreadPoolExecutor(min(4, max(1, (os.cpu_count() or 2)))) as ex:   # 4 proyek terpisah, aman paralel
        results = list(ex.map(run, jobs))
    print("\nRINGKASAN STRESS TEST")
    for fmt, caps, ok, n in results:
        print(f"  {'✓' if ok else '✗'} {fmt:<9} {'subtitle' if caps else 'tanpa subtitle':<15} {n} scene")
    sys.exit(0 if all(r[2] for r in results) else 1)


if __name__ == "__main__":
    main()
