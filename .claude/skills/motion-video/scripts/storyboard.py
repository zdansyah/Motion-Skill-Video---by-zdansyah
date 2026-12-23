"""Storyboard: load, parse narration cues, validate (sebelum render, murah & cepat)."""
import json
import os
import re

CUE_RE = re.compile(r"\[\[([A-Za-z0-9_\-]+)\]\]")
HERE = os.path.dirname(os.path.abspath(__file__))
ICONS = set(json.load(open(os.path.join(HERE, "..", "player", "icons.json"))).keys())

LAYOUTS = ["title", "section", "bullets", "steps", "stats", "split", "compare", "quote", "timeline", "bars", "outro",
           "statement", "bignum", "chart", "pictogram", "flow", "evidence", "demo", "reveal", "swap", "search", "hub"]
TRANSITIONS = ("fade", "push", "wipe", "cut")
CARDY = {"bullets", "steps", "compare", "stats"}          # layout "kartu berteks": kebanyakan → terasa slide
TONED = {"section", "statement", "bignum"}               # hanya ini yang boleh berlatar aksen penuh

# batas karakter supaya teks selalu muat di grid (lint browser tetap jadi hakim terakhir)
HEADLINE_MAX = {"steps": 64, "stats": 64, "compare": 64, "timeline": 64, "bars": 64, "bullets": 44, "split": 44,
                "chart": 64, "pictogram": 64, "flow": 64, "evidence": 44, "demo": 64, "reveal": 64, "search": 64, "hub": 64}
BY_N = {  # (title_max, text_max) berdasarkan jumlah item
    "steps": {2: (40, 120), 3: (30, 90), 4: (24, 60)},
    "timeline": {3: (30, 90), 4: (24, 60), 5: (18, 44)},
    "flow": {2: (30, 80), 3: (26, 70), 4: (22, 54), 5: (18, 40)},
}
VALUE_MAX = {1: 10, 2: 7, 3: 6}
# kata terpanjang yang muat utuh di judul kolom sempit (landscape); lebih panjang → kata terbelah dua baris
WORD_MAX = {"steps": {4: 13}, "timeline": {4: 16, 5: 13}, "flow": {4: 15, 5: 12}}
COUNT = {"bullets": (2, 4), "steps": (2, 4), "stats": (1, 3), "timeline": (3, 5), "bars": (2, 6), "split": (0, 4), "outro": (0, 3), "flow": (2, 5), "swap": (2, 5), "search": (3, 4), "hub": (3, 5)}
SWAP_MAX = {"landscape": (28, 20), "portrait": (30, 13)}   # (kalimat, kata yang berganti)


def shown_value(it, lang="id"):
    """Teks angka seperti yang tampil di layar (sama dengan fmtNum di runtime: pemisah ribuan)."""
    dec = int(it.get("decimals", 0))
    v = f"{float(it.get('value', 0)):,.{dec}f}"
    if it.get("group") is False:
        v = v.replace(",", "")
    if not str(lang).lower().startswith("en"):
        v = v.replace(",", "\x00").replace(".", ",").replace("\x00", ".")
    return f"{it.get('prefix','')}{v}{it.get('suffix','')}"


def load(project):
    path = os.path.join(project, "storyboard.json")
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def parse_narration(text):
    """-> (tokens, cues{name: token_index}). Marker [[x]] menempel ke KATA BERIKUTNYA."""
    tokens, cues, pending = [], {}, []
    for part in re.split(r"(\[\[[^\]]+\]\])", text or ""):
        m = CUE_RE.fullmatch(part)
        if m:
            pending.append(m.group(1))
            continue
        for w in part.split():
            for c in pending:
                cues[c] = len(tokens)
            pending = []
            tokens.append(w)
    for c in pending:  # marker di akhir kalimat -> pada akhir ucapan
        cues[c] = len(tokens) - 1 if tokens else 0
    return tokens, cues


def spoken_tokens(tokens, pronounce):
    """Terapkan kamus pelafalan. -> (spoken_text, start_index_of_each_original_token)."""
    out, starts, n = [], [], 0
    pr = {k.lower(): v for k, v in (pronounce or {}).items()}
    for t in tokens:
        core = re.sub(r"^[^\w]+|[^\w]+$", "", t)
        rep = pr.get(core.lower())
        spoken = t.replace(core, rep, 1) if rep and core else t
        starts.append(n)
        parts = spoken.split()
        out.extend(parts)
        n += len(parts)
    return " ".join(out), starts


def walk_cues(node, fn):
    """Panggil fn(dict, key_at, cue_name) untuk setiap `cue` / `xxxCue`."""
    if isinstance(node, dict):
        for k, v in list(node.items()):
            if k == "cue" and isinstance(v, str):
                fn(node, "at", v)
            elif k.endswith("Cue") and isinstance(v, str):
                fn(node, k[:-3] + "At", v)
            else:
                walk_cues(v, fn)
    elif isinstance(node, list):
        for v in node:
            walk_cues(v, fn)


def check_svg(path):
    """Ilustrasi garis untuk visual `draw`: flat, tanpa teks/skrip, warna hanya dari tema. -> daftar masalah."""
    try:
        t = open(path, encoding="utf-8").read()
    except (OSError, UnicodeDecodeError) as e:
        return [f"tidak bisa dibaca ({e})"]
    bad = []
    if not re.search(r"<svg\b[^>]*\bviewBox=", t):
        bad.append("wajib punya viewBox")
    for tag, why in (("script|foreignObject|image|iframe|use|style", "tidak didukung"), ("text|tspan", "teks harus lewat layout, bukan di dalam gambar"),
                     ("linearGradient|radialGradient|filter|pattern|mask", "video wajib flat")):
        m = re.search(rf"<({tag})\b", t, re.I)
        if m:
            bad.append(f"<{m.group(1)}> dilarang: {why}")
    if re.search(r"\son\w+\s*=|(?:href|src)\s*=|javascript:", t, re.I):
        bad.append("atribut event/tautan dilarang")
    if re.search(r"\sstyle\s*=", t):
        bad.append("pakai atribut fill/stroke, bukan style")
    for v in sorted(set(re.findall(r"(?:fill|stroke)\s*=\s*[\"']([^\"']+)[\"']", t))):
        if not re.fullmatch(r"none|currentColor|var\(--(?:accent|text|muted|line|surface|surface2|bg|tint)\)", v):
            bad.append(f"warna {v} bukan dari tema — pakai currentColor atau var(--accent|--text|--muted|--line|--surface|--tint)")
    return bad


def validate_story(sc, lay, meta, P, project, E, W):
    """Aturan 8 layout bercerita."""
    L = lambda k: len(str(sc.get(k) or ""))
    img = lambda p, name: (p and os.path.exists(os.path.join(project, p))) or E(f"{name} tidak ditemukan: {p}")
    num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)
    lang = meta.get("lang", "id")
    if lay == "statement":
        ls = sc.get("lines") or []
        if not 1 <= len(ls) <= 3:
            E(f"statement butuh 1–3 lines (ada {len(ls)})")
        for j, x in enumerate(ls):
            mx = 24 if not P else 28
            t = str(x.get("text", "")).replace("*", "")
            if not t or len(t) > mx:
                E(f"line {j+1}: {len(t)} karakter (1–{mx}). Ini teks raksasa — pecah jadi frasa pendek")
    if lay == "swap":
        lm, wm = SWAP_MAX["portrait" if P else "landscape"]
        for k, must in (("before", True), ("after", False)):
            n = len(str(sc.get(k) or "").replace("*", ""))
            if (must and not n) or n > lm:
                E(f"swap.{k}: {n} karakter ({'wajib, ' if must else ''}maks {lm}) — bagian kalimat yang tetap, mis. \"Cocok untuk\"")
        for j, x in enumerate(sc.get("items") or []):
            n = len(str(x.get("text") or ""))
            if not n or n > wm - (2 if P and x.get("icon") else 0):
                E(f"item {j+1}: text {n} karakter (1–{wm - (2 if P and x.get('icon') else 0)}). Satu–dua kata yang mengganti isi kalimat")
    if lay == "search":
        its = sc.get("items") or []
        if not 2 <= L("query") <= (22 if P else 34):
            E(f"search butuh `query` 2–{22 if P else 34} karakter (yang diketik)")
        if L("placeholder") > (22 if P else 34):
            E(f"placeholder > {22 if P else 34} karakter")
        for j, x in enumerate(its):
            if not x.get("title") or len(x["title"]) > (28 if P else 36) or len(x.get("text", "")) > (32 if P else 36):
                E(f"item {j+1}: title wajib ≤ {28 if P else 36}, text ≤ {32 if P else 36} karakter")
        m = sc.get("match", 1)
        m = m if isinstance(m, list) else [m]
        if not all(isinstance(x, int) and 1 <= x <= len(its) for x in m) or not 0 < len(set(m)) < max(2, len(its)):
            E("match = nomor item yang tersisa setelah disaring (mulai 1; sebagian saja, bukan semua)")
        elif sc.get("query"):  # hasil harus masuk akal: kata kunci benar-benar ada di item yang cocok saja
            q = sc["query"].lower().split()
            has = {j + 1 for j, x in enumerate(its) if any(w in f"{x.get('title', '')} {x.get('text', '')} {x.get('tags', '')}".lower() for w in q)}
            if has != set(m):
                W(f"kata \"{sc['query']}\" ada di item {sorted(has) or '-'} tapi match = {sorted(set(m))} — penonton melihat hasil yang tidak masuk akal. Samakan teksnya, atau isi `tags` bila cocoknya lewat makna")
        if "queryCue" not in sc:
            W("queryCue belum diisi — mulai mengetik sebaiknya saat kata kuncinya diucapkan")
    if lay == "hub":
        c = sc.get("hub") or {}
        if not c.get("label") or len(c["label"]) > (18 if P else 26):
            E(f"hub.label wajib, maks {18 if P else 26} karakter (nama pusatnya)")
        elif max(map(len, re.findall(r"[^\s\-/]+", c["label"]))) > (11 if P else 16):
            E(f"hub.label: kata terpanjang maks {11 if P else 16} huruf agar tidak terbelah")
        if c.get("icon") and c["icon"] not in ICONS:
            E(f"hub.icon '{c['icon']}' tidak ada")
        if c.get("logo") and not meta.get("logo"):
            E("hub.logo: meta.logo belum ada")
        if sc.get("dir", "in") not in ("in", "out"):
            E("dir: in (banyak → satu) | out (satu → banyak)")
        for j, x in enumerate(sc.get("items") or []):
            if not x.get("title") or len(x["title"]) > (22 if P else 28):
                E(f"item {j+1}: title wajib, maks {22 if P else 28} karakter")
    if lay == "bignum":
        if not num(sc.get("value")):
            E("bignum butuh `value` (angka)")
        elif len(shown_value(sc, lang)) > (9 if P else 12):
            E(f"nilai '{shown_value(sc, lang)}' terlalu panjang (maks {9 if P else 12}) — bulatkan, mis. 1,2 jt")
        if not sc.get("label") or L("label") > (70 if P else 90):
            E(f"bignum butuh `label` ≤ {70 if P else 90} karakter")
        if sc.get("from") is not None and not num(sc["from"]):
            E("from harus angka")
        c = sc.get("compare")
        if c:
            if not num(c.get("value")) or c.get("value", 0) <= 0 or not c.get("label"):
                E("compare butuh value > 0 dan label")
            if not sc.get("short"):
                E("compare butuh `short` = nama singkat angka utama (mis. \"Sekarang\")")
            if len(str(c.get("label", ""))) > 26 or L("short") > 26:
                E("short / compare.label > 26 karakter")
    if lay == "chart":
        pts = sc.get("points") or []
        lo, hi = 3, (7 if P else 12)
        if not lo <= len(pts) <= hi:
            E(f"chart butuh {lo}–{hi} points (ada {len(pts)})")
        lm = 7 if P or len(pts) > 8 else 12
        for j, x in enumerate(pts):
            if not num(x.get("value")):
                E(f"point {j+1}: wajib ada value")
            if len(str(x.get("label", ""))) > lm:
                E(f"point {j+1}: label > {lm} karakter")
            if num(x.get("value")) and len(shown_value({**sc, "value": x["value"]}, lang)) > 9:
                E(f"point {j+1}: angka terlalu panjang — pakai satuan (rb/jt)")
        f = sc.get("focus")
        if f is not None and (not isinstance(f, int) or not 1 <= f <= len(pts)):
            E("focus = nomor titik (mulai 1)")
    if lay == "pictogram":
        v, t = sc.get("value"), sc.get("total")
        if not isinstance(v, int) or not isinstance(t, int) or not (3 <= t <= (20 if P else 24)) or not 0 < v <= t:
            E(f"pictogram butuh value & total bulat (0 < value ≤ total, total 3–{20 if P else 24}); sederhanakan rasio, mis. 70% → 7 dari 10")
        if not sc.get("label") or L("label") > 60:
            E("pictogram butuh `label` ≤ 60 karakter")
    if lay == "evidence":
        d = sc.get("doc") or {}
        for k, mx, must in (("publisher", 26, True), ("date", 16, False), ("title", 70, False), ("excerpt", 170, True)):
            n = len(str(d.get(k) or "").replace("*", ""))
            if (must and not n) or n > mx:
                E(f"doc.{k}: {n} karakter ({'wajib, ' if must else ''}maks {mx})")
        if d.get("excerpt") and "*" not in d["excerpt"]:
            W("doc.excerpt tanpa *bagian kunci* — tidak ada yang distabilo")
        if d and "markCue" not in d:
            W("doc.markCue belum diisi — stabilo sebaiknya jatuh tepat saat kalimat itu diucapkan")
    if lay == "demo":
        if sc.get("frame", "browser") not in ("browser", "phone", "none"):
            E("frame: browser | phone | none")
        img(sc.get("src"), "src")
        st = sc.get("steps") or []
        if len(st) > (3 if P else 4):
            E(f"demo maks {3 if P else 4} steps")
        if len(str(sc.get("url") or "")) > 32:
            E("url > 32 karakter")
        for j, x in enumerate(st):
            if not x.get("label") or len(x["label"]) > (48 if P else 42):
                E(f"step {j+1}: label wajib, maks {48 if P else 42} karakter")
            if x.get("src"):
                img(x["src"], f"step {j+1}.src")
            box = [x.get(k) for k in "xywh"]
            if any(b is not None for b in box):
                if not all(num(b) and 0 <= b <= 1 for b in box) or box[0] + box[2] > 1.001 or box[1] + box[3] > 1.001 or not box[2] or not box[3]:
                    E(f"step {j+1}: x,y,w,h = pecahan 0–1 dari ukuran screenshot dan tidak keluar gambar")
    if lay == "reveal":
        for k in ("before", "after"):
            o = sc.get(k) or {}
            img(o.get("src"), f"{k}.src")
            if not o.get("label") or len(o["label"]) > 24:
                E(f"{k}.label wajib, maks 24 karakter")
        if "cue" not in (sc.get("after") or {}):
            W("after.cue belum diisi — sapuan sebaiknya jatuh saat hasilnya diucapkan")
    for key in ("lines", "points", "steps"):
        arr = [x for x in (sc.get(key) or []) if isinstance(x, dict)]
        miss = [j + 1 for j, x in enumerate(arr) if "cue" not in x]
        if miss and (key != "points" or len(miss) == len(arr)) and sc.get("narration"):
            W(f"{key} {miss if key != 'points' else 'semuanya'} tanpa cue → waktunya ditebak")
    if lay in ("bignum", "pictogram") and "valueCue" not in sc and sc.get("narration"):
        W("valueCue belum diisi — angka sebaiknya mulai berhitung saat diucapkan")


def validate_flow(scenes, meta, W):
    """Pemeriksaan satu video utuh: tidak terasa seperti slide deck, tidak ada scene yang 'beda sendiri'."""
    # demo di bingkai HP dan demo di browser tampil berbeda → dihitung sebagai jenis visual yang berbeda
    lays = [f"demo ({s.get('frame', 'browser')})" if s.get("layout") == "demo" else s.get("layout") for s in scenes]
    n = len(lays)
    for i in range(2, n):
        if lays[i] and lays[i] == lays[i - 1] == lays[i - 2]:
            W(f"[{scenes[i].get('id')}] layout '{lays[i]}' 3× berturut-turut — ganti salah satunya agar visual tidak monoton")
            break
    body = [x for x in lays if x not in ("title", "outro", "section")]
    if len(body) >= 6:
        k = sum(x in CARDY for x in body)
        if k / len(body) > 0.6:
            W(f"{k} dari {len(body)} scene isi berupa kartu teks — terasa seperti slide. Ubah sebagian jadi chart/bignum/pictogram/flow/demo/statement (lihat reference/storytelling.md)")
        if len(set(body)) < 4:
            W(f"hanya {len(set(body))} jenis layout untuk {len(body)} scene isi — variasikan sesuai isi")
    toned = [s for s in scenes if s.get("tone") == "accent"]
    if toned:
        sec = [s for s in scenes if s.get("layout") == "section"]
        ts = [s for s in toned if s.get("layout") == "section"]
        if ts and len(ts) != len(sec):
            W(f"tone accent dipakai di {len(ts)} dari {len(sec)} section — samakan semua section supaya tidak ada yang 'beda sendiri'")
        if len(toned) - len(ts) > 2 or len(toned) > max(2, n * 0.3):
            W(f"{len(toned)} scene berlatar aksen penuh — simpan untuk 1–2 momen istimewa (di luar section)")
    seen = {}
    for s in scenes:  # judul/tagline yang sama dua kali = tidak ada informasi baru (penutup boleh menggemakan pembuka)
        t = re.sub(r"[^\w ]", "", str(s.get("headline") or s.get("title") or "")).strip().lower()
        if t and t in seen and s.get("layout") != "outro":
            W(f"[{s.get('id')}] judul sama persis dengan [{seen[t]}] — beri informasi baru, atau gabungkan")
        seen.setdefault(t, s.get("id"))
    data = [s.get("id") for s in scenes if s.get("layout") in ("chart", "bars", "pictogram", "bignum") and "source" not in s]
    if data:
        W(f"data tanpa `source`: {', '.join(map(str, data))} — isi sumbernya, atau \"source\": false bila angka milik user sendiri. Jangan mengarang angka")


def texts_of(node):
    """Semua teks yang tampil/diucapkan di satu scene (tanpa penanda cue)."""
    if isinstance(node, dict):
        return " ".join(texts_of(v) for k, v in node.items() if k not in ("cue", "id", "layout", "src", "icon", "source") and not k.endswith("Cue"))
    if isinstance(node, list):
        return " ".join(texts_of(v) for v in node)
    return CUE_RE.sub("", str(node)) if isinstance(node, (str, int, float)) and not isinstance(node, bool) else ""


def coverage(scenes, must):
    """`meta.mustShow`: hal yang wajib ada di video → [(butir, [id scene])]. "a|b" = salah satu ejaan."""
    clean = lambda t: re.sub(r"\s+", " ", t.replace("*", "").lower())
    pool = [(s.get("id"), clean(texts_of(s))) for s in scenes]
    return [(m, [i for i, t in pool if any(a.strip() and a.strip().lower() in t for a in str(m).split("|"))]) for m in must]


def validate(sb, project):
    errs, warns = [], []
    meta = sb.get("meta", {})
    scenes = sb.get("scenes", [])
    if not scenes:
        errs.append("storyboard tidak punya scene")
    fmt = meta.get("format")
    if fmt not in ("landscape", "portrait"):
        errs.append("meta.format belum diputuskan. TANYAKAN user: video ini LANDSCAPE (16:9 1920×1080 — YouTube, presentasi, website) "
                    "atau PORTRAIT (9:16 1080×1920 — TikTok, Reels, Shorts, Status WA)? lalu isi \"landscape\" atau \"portrait\".")
    P = fmt == "portrait"
    CAPS = meta.get("captions") is True
    if not isinstance(meta.get("captions"), bool):
        errs.append("meta.captions belum diputuskan. TANYAKAN user: \"Mau pakai subtitle (teks ucapan) di video?\" "
                    "lalu isi true/false. Jangan menyalakan subtitle tanpa persetujuan user.")
    # --- gerbang tema & identitas: ikut proyek user, bukan dikarang ---
    pal = meta.get("palette") or {}
    th = meta.get("theme")
    if th not in ("dark", "light"):
        if len(pal) >= 2:
            errs.append("meta.theme belum diputuskan. Proyek user punya DUA tema (light & dark). TANYAKAN user: "
                        "\"Videonya mau tema DARK atau LIGHT?\" lalu isi meta.theme \"dark\" atau \"light\".")
        elif len(pal) == 1:
            errs.append(f"meta.theme belum diisi. Proyek user hanya punya tema {list(pal)[0]} → isi \"{list(pal)[0]}\".")
        else:
            errs.append("meta.theme belum diisi (\"dark\"/\"light\"). Baca dulu proyek user: build.py brand <proyek> --from <folder-kode-user>; "
                        "bila user tidak punya proyek/brand, TANYAKAN dark atau light.")
    elif pal and th not in pal:
        warns.append(f"meta.theme \"{th}\" tidak ada di proyek user (punya: {', '.join(pal)}) — warna diturunkan; pastikan user setuju")
    if not pal and not meta.get("brandSource") and "examples" not in os.path.abspath(project).split(os.sep):
        warns.append("warna belum dibaca dari proyek user (meta.palette kosong). Jika user punya website/aplikasi/kode: "
                     "build.py brand <proyek> --from <folder>. Jika tidak, konfirmasi warna/logo ke user — jangan dikarang.")
    if "examples" not in os.path.abspath(project).split(os.sep) and meta.get("brand") == "Motion Skill":
        warns.append("nama/logo masih contoh bawaan skill — ganti dengan milik user")
    import brand as BR
    for name, tp in pal.items():
        need = ("bg", "surface", "surface2", "line", "text", "muted", "accent")
        miss = [k for k in need if k not in tp]
        if miss:
            errs.append(f"meta.palette.{name}: kurang {', '.join(miss)}")
            continue
        bad = [k for k in need if not re.fullmatch(r"#[0-9A-Fa-f]{6}", str(tp[k]))]
        if bad:
            errs.append(f"meta.palette.{name}: {', '.join(bad)} harus hex solid #RRGGBB (tanpa gradasi/transparansi)")
            continue
        if tp.get("fill") is not None and not re.fullmatch(r"#[0-9A-Fa-f]{6}", str(tp["fill"])):
            errs.append(f"meta.palette.{name}: fill harus hex solid #RRGGBB")
        c = {k: BR.parse_color(tp[k]) for k in need}
        if BR.contrast(c["text"], c["bg"]) < 4.5:
            errs.append(f"meta.palette.{name}: teks {tp['text']} vs latar {tp['bg']} kontras {BR.contrast(c['text'], c['bg']):.1f}:1 (< 4.5) — tidak terbaca")
        if BR.contrast(c["muted"], c["bg"]) < 3.5:
            errs.append(f"meta.palette.{name}: muted {tp['muted']} kontras {BR.contrast(c['muted'], c['bg']):.1f}:1 — terlalu samar")
        if BR.contrast(c["accent"], c["bg"]) < 2:
            errs.append(f"meta.palette.{name}: aksen {tp['accent']} nyaris tak terlihat di latar {tp['bg']}")
    if meta.get("accent") and not re.fullmatch(r"#[0-9A-Fa-f]{6}", str(meta["accent"])):
        errs.append("meta.accent harus hex solid #RRGGBB")
    for k in ("sfx",):
        if k in meta and not isinstance(meta[k], bool):
            errs.append(f"meta.{k} harus true/false")
    if meta.get("shape") and meta["shape"] not in ("rounded", "soft", "sharp"):
        errs.append("meta.shape: rounded | soft | sharp (diambil dari radius komponen proyek user)")
    if meta.get("transitions") and meta["transitions"] not in ("auto",) + TRANSITIONS:
        errs.append(f"meta.transitions: auto | {' | '.join(TRANSITIONS)}")
    if meta.get("fps", 30) not in (24, 25, 30, 60):
        errs.append("meta.fps harus 24/25/30/60")
    for k in ("logo", "music"):
        if meta.get(k) and not os.path.exists(os.path.join(project, meta[k])):
            errs.append(f"meta.{k}: file tidak ditemukan: {meta[k]}")
    must = meta.get("mustShow")
    if must is not None and not (isinstance(must, list) and all(isinstance(x, str) and x.strip() for x in must)):
        errs.append("meta.mustShow harus daftar teks, mis. [\"gratis ongkir\", \"garansi|bergaransi\"]")
    elif must:
        for m, ids in coverage(scenes, must):
            if not ids:
                errs.append(f"\"{m}\" wajib ada (meta.mustShow) tapi tidak diucapkan/ditampilkan di scene mana pun")
    seen = set()
    for i, sc in enumerate(scenes):
        sid = sc.get("id", f"#{i}")
        E = lambda m: errs.append(f"[{sid}] {m}")
        W = lambda m: warns.append(f"[{sid}] {m}")
        if not re.fullmatch(r"[a-z0-9_\-]+", str(sc.get("id", ""))):
            E("id wajib huruf kecil/angka/_/-")
        if sid in seen:
            E("id duplikat")
        seen.add(sid)
        lay = sc.get("layout")
        if lay not in LAYOUTS:
            E(f"layout '{lay}' tidak dikenal. Pilih: {', '.join(LAYOUTS)}")
            continue
        tokens, cues = parse_narration(sc.get("narration", ""))
        if not tokens and not sc.get("hold"):
            E("narration kosong dan tidak ada `hold` (detik)")
        td = sc.get("targetDuration")
        if td is not None and (not isinstance(td, (int, float)) or td < 3):
            E("targetDuration harus angka detik ≥ 3")
        if td and sc.get("hold"):
            E("pakai salah satu: targetDuration atau hold")
        if len(tokens) > 110 and not td:
            W(f"narasi {len(tokens)} kata (>110) — pecah jadi 2 scene agar visual tetap segar")

        hd = sc.get("headline") or sc.get("title") or ""
        if lay in ("title", "outro") and not sc.get("title"):
            E("wajib ada `title`")
        if lay in ("title", "outro") and len(sc.get("title", "")) > 44:
            E(f"title {len(sc['title'])} karakter (maks 44)")
        if lay == "section" and len(sc.get("title", "")) > 40:
            E(f"title {len(sc['title'])} karakter (maks 40)")
        if lay in HEADLINE_MAX:
            if not sc.get("headline"):
                E("wajib ada `headline`")
            elif len(sc["headline"]) > (52 if P else HEADLINE_MAX[lay]):
                E(f"headline {len(sc['headline'])} karakter (maks {52 if P else HEADLINE_MAX[lay]} untuk {lay}/{fmt})")
        if P and lay in ("title", "outro") and len(sc.get("title", "")) > 40:
            E(f"title {len(sc['title'])} karakter (maks 40 untuk portrait)")
        if len(sc.get("subtitle", "")) > (90 if P else 110):
            E("subtitle > 110 karakter")
        if len(sc.get("lede", "")) > (110 if P else 130):
            E("lede > 130 karakter")

        items = sc.get("items", [])
        if lay in COUNT:
            lo, hi = COUNT[lay]
            if P and lay == "timeline":
                hi = 4
            if P and lay == "split":
                hi = 3
            if P and CAPS and lay in ("bullets", "steps", "timeline"):
                hi = 3  # portrait + subtitle: ruang vertikal tinggal ±1250px
            if not (lo <= len(items) <= hi):
                E(f"{lay} butuh {lo}–{hi} item (ada {len(items)})")
        n = len(items)
        for j, it in enumerate(items):
            for key in ("icon",):
                if it.get(key) and it[key] not in ICONS:
                    E(f"item {j+1}: icon '{it[key]}' tidak ada. Lihat player/icons.json")
            if lay in BY_N and (P or n in BY_N[lay]):
                tm, xm = (34, 90) if P else BY_N[lay][n]
                if len(it.get("title", "")) > tm:
                    E(f"item {j+1}: title {len(it['title'])} karakter (maks {tm} untuk {n} item)")
                if len(it.get("text", "")) > xm:
                    E(f"item {j+1}: text {len(it['text'])} karakter (maks {xm} untuk {n} item)")
            wm = (WORD_MAX.get(lay) or {}).get(n) if not P else None
            if wm:
                longw = max((re.findall(r"[^\s\-/.,:;]+", it.get("title", "")) or [""]), key=len)
                if len(longw) > wm:
                    E(f"item {j+1}: kata '{longw}' ({len(longw)} huruf) terlalu panjang untuk {n} kolom (maks {wm}) — "
                      f"ganti kata yang lebih pendek atau kurangi item, agar kata tidak terbelah")
            if lay == "bullets":
                if not it.get("title"):
                    E(f"item {j+1}: wajib ada title")
                if len(it.get("title", "")) > 34:
                    E(f"item {j+1}: title > 34 karakter")
                if len(it.get("text", "")) > 80:
                    E(f"item {j+1}: text > 80 karakter")
            if lay == "stats":
                if "value" not in it:
                    E(f"item {j+1}: wajib ada value (angka)")
                else:
                    shown = shown_value(it, meta.get("lang", "id"))
                    if len(shown) > (8 if P else VALUE_MAX.get(n, 6)):
                        E(f"item {j+1}: nilai '{shown}' terlalu panjang untuk {n} tile (maks {8 if P else VALUE_MAX.get(n,6)})")
                if len(it.get("label", "")) > 40:
                    E(f"item {j+1}: label > 40 karakter")
            if lay == "bars":
                if "value" not in it:
                    E(f"item {j+1}: wajib ada value")
                if len(it.get("label", "")) > 20:
                    E(f"item {j+1}: label > 20 karakter")
            if lay in ("split", "outro") and len(it.get("text", "")) > (70 if lay == "split" else 28):
                E(f"item {j+1}: text terlalu panjang")
            if lay == "timeline" and len(it.get("label", "")) > 12:
                E(f"item {j+1}: label > 12 karakter")
        if lay == "compare":
            for side in ("left", "right"):
                o = sc.get(side) or {}
                hi_pts = 3 if P else 4
                if not o.get("title") or not (2 <= len(o.get("points", [])) <= hi_pts):
                    E(f"{side}: butuh title + 2–{hi_pts} points")
                if len(o.get("title", "")) > 28:
                    E(f"{side}.title > 28 karakter")
                pmax = 44 if (P and CAPS) else 60
                for p in o.get("points", []):
                    if len(p) > pmax:
                        E(f"{side}: point > {pmax} karakter: '{p[:30]}…'")
        if lay == "quote":
            if not sc.get("text"):
                E("quote butuh `text`")
            elif len(sc["text"]) > (110 if P else 140):
                E(f"quote text > {110 if P else 140} karakter")
        if lay == "split":
            v = sc.get("visual") or {}
            if v.get("type", "icon") not in ("icon", "image", "code", "phone", "draw"):
                E("visual.type: icon | image | code | phone | draw")
            if v.get("type") == "draw":
                f = os.path.join(project, v.get("src", "-"))
                if not os.path.exists(f):
                    E(f"visual.src tidak ditemukan: {v.get('src')}")
                else:
                    for b in check_svg(f):
                        E(f"{v['src']}: {b}")
            if v.get("type") == "phone":
                if len(v.get("badge", "")) > 22:
                    E("visual.badge > 22 karakter")
                if v.get("badgeIcon") and v["badgeIcon"] not in ICONS:
                    E(f"visual.badgeIcon '{v['badgeIcon']}' tidak ada")
            for ic in [v.get("icon")] + list(v.get("icons", [])):
                if ic and ic not in ICONS:
                    E(f"visual icon '{ic}' tidak ada")
            if v.get("type") in ("image", "phone") and not os.path.exists(os.path.join(project, v.get("src", "-"))):
                E(f"visual.src tidak ditemukan: {v.get('src')}")
            if v.get("type") == "code" and not (1 <= len(v.get("lines", [])) <= 9):
                E("visual code: 1–9 baris")
            if any(len(x) > 34 for x in v.get("lines", [])):
                E("visual code: baris > 34 karakter")
        validate_story(sc, lay, meta, P, project, E, W)
        if len(str(sc.get("source") or "")) > (44 if P else 80):
            E(f"source > {44 if P else 80} karakter")
        if sc.get("source") and lay in ("title", "outro", "section", "bullets", "split", "quote", "statement", "evidence", "reveal", "swap"):
            W(f"`source` tidak ditampilkan di layout {lay} — evidence memakai doc.publisher; lainnya sebutkan di narasi/outro")
        if sc.get("transition") and sc["transition"] not in TRANSITIONS:
            E(f"transition: {' | '.join(TRANSITIONS)}")
        if sc.get("tone") and (sc["tone"] != "accent" or lay not in TONED):
            E(f"tone hanya \"accent\" dan hanya untuk {', '.join(sorted(TONED))}")
        if sc.get("mark"):
            if sc["mark"] not in ("underline", "marker"):
                E("mark: underline | marker")
            for m in re.findall(r"\*([^*]+)\*", sc.get("headline", "")) or [""]:
                if not m or len(m) > 16:
                    E("mark butuh *kata* di headline, maks 16 karakter")
        if sc.get("icon") and sc["icon"] not in ICONS:
            E(f"icon '{sc['icon']}' tidak ada")

        # --- cue ---
        used = set()

        def chk(node, key, name):
            used.add(name)
            if name not in cues:
                E(f"cue [[{name}]] dipakai di storyboard tapi tidak ada di narration")

        walk_cues(sc, chk)
        for name in cues:
            if name not in used:
                W(f"marker [[{name}]] di narasi tidak dipakai elemen mana pun")
        if tokens and lay in ("bullets", "steps", "stats", "timeline", "bars", "outro", "split", "flow", "swap", "hub"):
            miss = [j + 1 for j, it in enumerate(items) if "cue" not in it]
            if miss:
                W(f"item {miss} tanpa cue → waktunya ditebak rata. Tambahkan [[cue]] di narasi agar tepat dengan suara")
        if lay == "compare" and tokens:
            for side in ("left", "right"):
                if "cue" not in (sc.get(side) or {}):
                    W(f"{side} tanpa cue")
    validate_flow(scenes, meta, warns.append)
    return errs, warns
