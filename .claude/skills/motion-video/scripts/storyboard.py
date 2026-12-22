"""Storyboard: load, parse narration cues, validate (sebelum render, murah & cepat)."""
import json
import os
import re
import subprocess

CUE_RE = re.compile(r"\[\[([A-Za-z0-9_\-]+)\]\]")
HERE = os.path.dirname(os.path.abspath(__file__))
ICONS = set(json.load(open(os.path.join(HERE, "..", "player", "icons.json"))).keys())

LAYOUTS = ["title", "section", "bullets", "steps", "stats", "split", "compare", "quote", "timeline", "bars", "outro", "kinetic", "demo", "line", "donut", "clip"]
TRANSITIONS = ("auto", "slide", "wipe", "zoom", "fade", "morph", "none")
MORPH_FROM = ("title", "bullets", "steps", "stats", "split", "compare")  # layout yang punya kotak/ikon untuk disambung
MORPH_TO = ("split", "title", "outro")  # layout yang punya panel/ikon besar sebagai tujuan

# batas karakter supaya teks selalu muat di grid (lint browser tetap jadi hakim terakhir)
HEADLINE_MAX = {"steps": 64, "stats": 64, "compare": 64, "timeline": 64, "bars": 64, "bullets": 44, "split": 44, "demo": 44, "line": 64, "donut": 44}
BY_N = {  # (title_max, text_max) berdasarkan jumlah item
    "steps": {2: (40, 120), 3: (30, 90), 4: (24, 60)},
    "timeline": {3: (30, 90), 4: (24, 60), 5: (18, 44)},
}
VALUE_MAX = {1: 10, 2: 7, 3: 6}
# kata terpanjang yang muat utuh di judul kolom sempit (landscape); lebih panjang → kata terbelah dua baris
WORD_MAX = {"steps": {4: 13}, "timeline": {4: 16, 5: 13}}
COUNT = {"bullets": (2, 4), "steps": (2, 4), "stats": (1, 3), "timeline": (3, 5), "bars": (2, 6), "split": (0, 4), "outro": (0, 3), "kinetic": (1, 6), "demo": (1, 5), "line": (3, 8), "donut": (2, 5), "clip": (0, 3)}
DEV_RATIO = {"phone": 2.05, "browser": 9 / 16}  # tinggi/lebar layar demo; sama dengan runtime.js & theme.css
MARKS = ("circle", "underline", "highlight", "strike")  # coretan pada kata (field `marks`)
TAP = 0.65  # detik dari kursor mulai bergerak (cue) sampai klik


def shown_value(it, lang="id"):
    """Teks angka seperti yang tampil di layar (sama dengan fmtNum di runtime: pemisah ribuan)."""
    dec = int(it.get("decimals", 0))
    v = f"{float(it.get('value', 0)):,.{dec}f}"
    if it.get("group") is False:
        v = v.replace(",", "")
    if not str(lang).lower().startswith("en"):
        v = v.replace(",", "\x00").replace(".", ",").replace("\x00", ".")
    return f"{it.get('prefix','')}{v}{it.get('suffix','')}"


def image_size(path):
    """(lebar, tinggi) piksel, atau None bila bukan gambar yang bisa dibaca."""
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0:s=x", path], capture_output=True, text=True)
    m = re.match(r"(\d+)x(\d+)", r.stdout)
    return (int(m.group(1)), int(m.group(2))) if m else None


def video_info(path):
    """{w, h (setelah rotasi), dur, audio, hdr} atau None bila bukan video."""
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height,color_transfer,color_space,duration:stream_side_data=rotation:format=duration", "-of", "json", path], capture_output=True, text=True)
    try:
        j = json.loads(r.stdout)
        v = next(s for s in j["streams"] if s.get("codec_type") == "video" and s.get("width"))
        dur = float(v.get("duration") or j["format"]["duration"])
    except (ValueError, KeyError, StopIteration):
        return None
    w, h = v["width"], v["height"]
    if any(abs(int(d.get("rotation", 0))) % 180 == 90 for d in v.get("side_data_list", [])):
        w, h = h, w
    return {"w": w, "h": h, "dur": dur, "audio": any(s.get("codec_type") == "audio" for s in j["streams"]), "cs": v.get("color_space") or "unknown", "hdr": v.get("color_transfer") in ("arib-std-b67", "smpte2084")}


def clip_of(sc):
    """Objek klip video pada scene (layout `clip`, atau `split` dengan visual.type clip), atau None."""
    if sc.get("layout") == "clip":
        return sc.get("clip")
    v = sc.get("visual") or {}
    return v if sc.get("layout") == "split" and v.get("type") == "clip" else None


def check_clip(sc, project, tokens, P, E, W):
    c = clip_of(sc)
    if not isinstance(c, dict) or not c.get("src"):
        return E("clip butuh `src` = file video asli user, mis. {\"src\":\"assets/toko.mp4\"}")
    f = os.path.join(project, c["src"])
    vi = video_info(f) if os.path.isfile(f) else None
    if not vi or vi["dur"] < 0.2:
        return E(f"clip.src tidak ditemukan / bukan video: {c['src']}")
    num = lambda x: isinstance(x, (int, float)) and not isinstance(x, bool)
    a, b = c.get("from", 0), c.get("to", vi["dur"])
    if not num(a) or not num(b) or not 0 <= a < b or b > vi["dur"] + 0.05:
        return E(f"clip from/to harus detik di dalam video (0–{vi['dur']:.1f}) dan from < to")
    if not num(c.get("volume", 0)) or not 0 <= c.get("volume", 0) <= 1:
        E("clip.volume harus 0–1 (bawaan 0 = tanpa suara)")
    for k in ("loop", "speech"):
        if k in c and not isinstance(c[k], bool):
            E(f"clip.{k} harus true/false")
    if c.get("fit") not in (None, "cover", "contain"):
        E('clip.fit harus "cover" (penuh, tepi terpotong) atau "contain" (utuh)')
    if c.get("align") not in (None, "center", "top", "bottom", "left", "right"):
        E("clip.align harus center | top | bottom | left | right")
    if (c.get("volume") or c.get("speech")) and not vi["audio"]:
        E(f"{c['src']} tidak punya suara — hapus volume/speech")
    if c.get("speech"):
        if not tokens:
            E("clip.speech: isi `narration` dengan transkrip ucapan di video (jadi subtitle & cue)")
        elif not 0.8 <= len(tokens) / (b - a) <= 5:
            W(f"transkrip {len(tokens)} kata untuk {b - a:.1f} dtk video — periksa from/to dan transkripnya")
        if sc.get("targetDuration") or c.get("loop") or c.get("cue"):
            E("clip.speech tidak bisa digabung dengan targetDuration/loop/cue (gerak bibir harus pas dengan suara)")
    if vi["w"] / vi["h"] > 1.2 and P and sc["layout"] == "clip" and c.get("fit") != "contain":
        W("video mendatar di layar portrait: sisi kiri-kanan terpotong — cek `align`, atau pakai split dengan visual clip")
    if vi["w"] / vi["h"] < 0.9 and not P and sc["layout"] == "clip" and c.get("fit") != "contain":
        W("video tegak di layar landscape: atas-bawah terpotong banyak — lebih baik split dengan visual clip")


def scene_strings(node, skip=("narration", "marks", "src", "id", "cue", "chapter", "url")):
    """Semua teks yang tampil di scene (tanda *sorot* dibuang)."""
    if isinstance(node, str):
        return [" ".join(node.replace("*", "").split())]
    if isinstance(node, list):
        return [s for x in node for s in scene_strings(x)]
    if isinstance(node, dict):
        return [s for k, v in node.items() if k not in skip and not k.endswith("Cue") for s in scene_strings(v)]
    return []


def check_marks(sc, E):
    ms = sc["marks"]
    if not isinstance(ms, list) or not 1 <= len(ms) <= 3 or not all(isinstance(m, dict) for m in ms):
        return E("marks harus daftar 1–3 coretan [{\"type\":\"circle\",\"text\":\"…\",\"cue\":\"x\"}]")
    pool = [s.lower() for s in scene_strings(sc)]
    for j, m in enumerate(ms):
        if m.get("type") not in MARKS:
            E(f"marks[{j + 1}].type harus {' | '.join(MARKS)}")
        t = " ".join(str(m.get("text", "")).split())
        whole = re.compile(r"(?<!\w)" + re.escape(t.lower()) + r"(?!\w|[.,]\d)")  # kata utuh: "Rp99" tidak boleh mengenai separuh "Rp99.000"
        if m.get("cue") is not None and not isinstance(m["cue"], str):
            E(f"marks[{j + 1}].cue harus teks nama penanda, mis. \"x\"")
        if not t or not any(whole.search(s) for s in pool):
            E(f"marks[{j + 1}].text '{t}' tidak ada (sebagai kata utuh) di teks scene ini — tulis persis seperti di layar")
        elif len(t) > 28:
            E(f"marks[{j + 1}].text > 28 karakter — coret kata kuncinya saja")


def check_demo(sc, project, P, CAPS, E, W):
    """Layout `demo`: ikuti urutan aksi layar demi layar, pastikan tiap target benar-benar ada DAN terlihat saat ditekan."""
    dev = sc.get("device", "phone")
    if dev not in DEV_RATIO:
        return E("device harus \"phone\" atau \"browser\"")
    if dev == "browser" and not P and len(sc.get("headline", "")) > 36:
        E(f"headline {len(sc['headline'])} karakter (maks 36 untuk demo browser landscape)")
    if len(sc.get("url", "")) > (30 if P else 40):
        E(f"url > {30 if P else 40} karakter")
    screens, size = sc.get("screens") or [], []
    if not 1 <= len(screens) <= 6:
        return E("demo butuh `screens`: 1–6 screenshot asli [{\"src\":\"assets/layar.png\"}]")
    for j, s in enumerate(screens):
        f = os.path.join(project, s.get("src") or "-")
        wh = image_size(f) if os.path.isfile(f) else None
        if not wh:
            return E(f"screens[{j + 1}].src tidak ditemukan / bukan gambar: {s.get('src')}")
        if wh[1] / wh[0] < DEV_RATIO[dev] * 0.97:
            W(f"screens[{j + 1}] {wh[0]}×{wh[1]} lebih pendek dari layar {dev} → ada ruang kosong di bawahnya (ideal tinggi ≥ {DEV_RATIO[dev]:.2f}× lebar)")
        size.append(wh)
    cur, top = 0, 0.0  # layar aktif & posisi gulir (px screenshot)
    tmax = 34 if P else 40
    for j, it in enumerate(sc.get("items", [])):
        n, do = j + 1, it.get("do")
        w, hh = size[cur]
        view = w * DEV_RATIO[dev]
        if len(it.get("text", "")) > tmax:
            E(f"item {n}: text > {tmax} karakter")
        if do not in ("tap", "zoom", "scroll", "show"):
            E(f"item {n}: `do` harus tap | zoom | scroll | show")
            continue
        if do in ("tap", "zoom"):
            t = it.get("target")
            if not (isinstance(t, list) and len(t) == 4 and all(isinstance(x, (int, float)) for x in t) and t[2] > 0 and t[3] > 0):
                E(f"item {n}: `target` harus [x, y, lebar, tinggi] dalam piksel screenshot {cur + 1} ({w}×{hh})")
                continue
            if t[0] < 0 or t[1] < 0 or t[0] + t[2] > w or t[1] + t[3] > hh:
                E(f"item {n}: target {t} di luar screenshot {cur + 1} ({w}×{hh})")
            elif not (top - 1 <= t[1] + t[3] / 2 <= top + view + 1):
                E(f"item {n}: target di y={t[1]} tidak terlihat (layar menampilkan y {top:.0f}–{top + view:.0f}) — beri item `scroll` dulu, mis. \"to\": {max(0, int(t[1] - view / 2))}")
            z = it.get("zoom")
            if z is not None and not (isinstance(z, (int, float)) and 1 <= z <= 3):
                E(f"item {n}: zoom harus 1–3")
        if do == "scroll":
            if not isinstance(it.get("to"), (int, float)) or not 0 <= it["to"] <= hh:
                E(f"item {n}: scroll butuh `to` = posisi y (0–{hh}) yang jadi tepi atas layar")
                continue
            if hh <= view * 1.02:
                W(f"item {n}: screenshot {cur + 1} tidak lebih tinggi dari layar — scroll tidak akan bergerak")
            top = min(it["to"], max(0, hh - view))
        go = it.get("go")
        if do == "show" and go is None:
            E(f"item {n}: show butuh `go` (nomor screens)")
        if go is not None:
            if do not in ("tap", "show") or not isinstance(go, int) or not 1 <= go <= len(size):
                E(f"item {n}: go hanya untuk tap/show dan harus 1–{len(size)}")
            else:
                cur, top = go - 1, 0.0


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


SATUAN = "nol satu dua tiga empat lima enam tujuh delapan sembilan sepuluh sebelas".split()


def terbilang(n):
    if n < 12:
        return SATUAN[n]
    if n < 20:
        return SATUAN[n - 10] + " belas"
    for base, name in ((10 ** 12, "triliun"), (10 ** 9, "miliar"), (10 ** 6, "juta"), (1000, "ribu"), (100, "ratus"), (10, "puluh")):
        if n >= base:
            q, r = divmod(n, base)
            head = "se" + name if q == 1 and name in ("ribu", "ratus") else f"{terbilang(q)} {name}"
            return head + (" " + terbilang(r) if r else "")


def spell_id(tok):
    """'17,5%' -> 'tujuh belas koma lima persen'; 'Rp2.450.000' -> '… rupiah'. None bila polanya tidak pasti."""
    m = re.fullmatch(r"(Rp)?(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d+))?(%)?", tok)
    if not m or len(m.group(2)) > 19 or (len(m.group(2)) > 1 and m.group(2)[0] == "0"):
        return None
    s = terbilang(int(m.group(2).replace(".", "")))
    if m.group(3):
        s += " koma " + " ".join(SATUAN[int(c)] for c in m.group(3))
    return s + (" persen" if m.group(4) else "") + (" rupiah" if m.group(1) else "")


def risky_speech(tokens, pronounce, lang="id"):
    """Kata yang rawan salah dibaca TTS: angka, simbol, singkatan. -> [saran]"""
    pr, out = {k.lower() for k in (pronounce or {})}, []
    for t in tokens:
        core = re.sub(r"^[^\w]+|[^\w%]+$", "", t)
        if not core or core.lower() in pr or re.sub(r"[^\w]+$", "", core).lower() in pr:
            continue
        if re.search(r"\d", core) or re.search(r"[%&@/+=$€#]", t) or core == "Rp":
            s = spell_id(core) if str(lang).lower().startswith("id") else None
            out.append(f"'{core}'" + (f" → \"{s}\"" if s else ""))
        elif re.fullmatch(r"[A-Z]{2,6}", core):
            out.append(f"'{core}' (singkatan → meta.pronounce)")
    return list(dict.fromkeys(out))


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
        c = {k: BR.parse_color(tp[k]) for k in need}
        if BR.contrast(c["text"], c["bg"]) < 4.5:
            errs.append(f"meta.palette.{name}: teks {tp['text']} vs latar {tp['bg']} kontras {BR.contrast(c['text'], c['bg']):.1f}:1 (< 4.5) — tidak terbaca")
        if BR.contrast(c["muted"], c["bg"]) < 3.5:
            errs.append(f"meta.palette.{name}: muted {tp['muted']} kontras {BR.contrast(c['muted'], c['bg']):.1f}:1 — terlalu samar")
        if BR.contrast(c["accent"], c["bg"]) < 2:
            errs.append(f"meta.palette.{name}: aksen {tp['accent']} nyaris tak terlihat di latar {tp['bg']}")
    if meta.get("accent") and not re.fullmatch(r"#[0-9A-Fa-f]{6}", str(meta["accent"])):
        errs.append("meta.accent harus hex solid #RRGGBB")
    for k in ("sfx", "camera"):
        if k in meta and not isinstance(meta[k], bool):
            errs.append(f"meta.{k} harus true/false")
    if meta.get("captionStyle") not in (None, "phrase", "word"):
        errs.append('meta.captionStyle harus "phrase" (per frasa) atau "word" (kata aktif disorot)')
    if meta.get("motion") not in (None, "dynamic", "calm"):
        errs.append('meta.motion harus "dynamic" atau "calm"')
    if meta.get("transition") is not None and (meta["transition"] not in TRANSITIONS or meta["transition"] == "morph"):
        errs.append(f"meta.transition harus salah satu: {', '.join(x for x in TRANSITIONS if x != 'morph')} (morph hanya per scene)")
    if meta.get("fps", 30) not in (24, 25, 30, 60):
        errs.append("meta.fps harus 24/25/30/60")
    for k in ("logo", "music"):
        if meta.get(k) and not os.path.exists(os.path.join(project, meta[k])):
            errs.append(f"meta.{k}: file tidak ditemukan: {meta[k]}")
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
        if not tokens and not sc.get("hold") and lay != "clip":
            E("narration kosong dan tidak ada `hold` (detik)")
        risky = risky_speech(tokens, meta.get("pronounce"), meta.get("lang", "id"))
        if risky:
            W(f"narasi rawan salah baca oleh TTS: {'; '.join(risky[:6])}{' …' if len(risky) > 6 else ''} — eja sebagaimana diucapkan (teks layar boleh angka)")
        tr = sc.get("transition")
        if tr is not None:
            ty = tr.get("type") if isinstance(tr, dict) else tr
            if ty not in TRANSITIONS:
                E(f"transition '{ty}' tidak dikenal. Pilih: {', '.join(TRANSITIONS)}")
            elif ty == "morph":
                pv = scenes[i - 1] if i else {}
                if pv.get("layout") not in MORPH_FROM or lay not in MORPH_TO:
                    E(f"transition morph: scene sebelumnya harus {'/'.join(MORPH_FROM)} dan scene ini harus {'/'.join(MORPH_TO)}")
                fr = tr.get("from") if isinstance(tr, dict) else None
                cnt = 2 if pv.get("layout") == "compare" else len(pv.get("items", []))
                if fr is not None and (not isinstance(fr, int) or not 1 <= fr <= cnt):
                    E(f"transition.from harus nomor item scene sebelumnya (1–{cnt})")
        for k in ("focus", "camera"):
            if k in sc and not isinstance(sc[k], bool):
                E(f"{k} harus true/false")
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
            if P and lay == "line":
                hi = 6
            if P and CAPS and lay in ("bullets", "steps", "timeline", "bars"):
                hi = 5 if lay == "bars" else 3  # portrait + subtitle: ruang vertikal tinggal ±1100px
            if not (lo <= len(items) <= hi):
                E(f"{lay} butuh {lo}–{hi} item (ada {len(items)})")
        n = len(items)
        for j, it in enumerate(items):
            for key in ("icon",):
                if it.get(key) and it[key] not in ICONS:
                    E(f"item {j+1}: icon '{it[key]}' tidak ada. Lihat player/icons.json")
            if lay in BY_N and (P or n in BY_N[lay]):
                tm, xm = (34, 56 if n == 4 and lay == "steps" else 90) if P else BY_N[lay][n]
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
                bmax = 56 if P and n == 4 else 80
                if len(it.get("text", "")) > bmax:
                    E(f"item {j+1}: text > {bmax} karakter")
            if lay == "kinetic":
                kmax = 32 if P else 40
                if not it.get("text"):
                    E(f"item {j+1}: wajib ada text")
                if len(it.get("text", "")) > kmax:
                    E(f"item {j+1}: teks kinetik {len(it['text'])} karakter (maks {kmax}) — ambil kata kuncinya saja")
                wk = 15 if P else 24
                for w in re.findall(r"[^\s\-/.,:;*]+", it.get("text", "")):
                    if len(w) > wk:
                        E(f"item {j+1}: kata '{w}' ({len(w)} huruf) terlalu panjang untuk teks kinetik {fmt} (maks {wk})")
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
        if lay == "clip" or clip_of(sc):
            check_clip(sc, project, tokens, P, E, W)
        if lay == "clip":
            if len(hd) > 44:
                E(f"headline {len(hd)} karakter (maks 44)")
            if len(sc.get("lede", "")) > 60:
                E("lede > 60 karakter untuk clip")
        if "marks" in sc:
            check_marks(sc, E)
        if lay in ("line", "donut"):
            vals = [it.get("value") for it in items]
            if not all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in vals):
                E("tiap item wajib ada `value` (angka)")
            elif lay == "line":
                lm = (6 if n > 5 else 7 if n > 4 else 9) if P else (10 if n > 6 else 14)
                vm = (6 if n > 5 else 7 if n > 4 else 9) if P else 10
                for j, it in enumerate(items):
                    if not it.get("label") or len(it["label"]) > lm:
                        E(f"item {j+1}: label wajib, maks {lm} karakter untuk {n} titik")
                    shown = shown_value({**{k: sc[k] for k in ("prefix", "suffix", "decimals") if k in sc}, **it}, meta.get("lang", "id"))
                    if len(shown) > vm:
                        E(f"item {j+1}: nilai '{shown}' terlalu panjang (maks {vm}) — pakai satuan ringkas (jt, rb)")
                if len(set(vals)) == 1:
                    W("semua nilai sama — grafik garis jadi datar; pakai stats")
                if "min" in sc and (not isinstance(sc["min"], (int, float)) or sc["min"] >= min(vals)):
                    E("min harus angka lebih kecil dari semua value")
            else:
                for j, it in enumerate(items):
                    if not it.get("label") or len(it["label"]) > 20:
                        E(f"item {j+1}: label wajib, maks 20 karakter")
                if min(vals, default=1) <= 0:
                    E("donat: semua value harus > 0")
                if sc.get("suffix") == "%" and sum(vals) > 100.5:
                    E(f"donat: jumlah {sum(vals):g}% melebihi 100%")
                c = sc.get("center")
                if c is not None and (not isinstance(c, dict) or not c.get("value") or len(str(c["value"])) > 7 or len(c.get("label", "")) > 14):
                    E("center: {\"value\": teks ≤ 7, \"label\": ≤ 14}")
        if lay == "demo":
            check_demo(sc, project, P, CAPS, E, W)
        if lay == "compare":
            for side in ("left", "right"):
                o = sc.get(side) or {}
                hi_pts = 3 if P else 4
                if not o.get("title") or not (2 <= len(o.get("points", [])) <= hi_pts):
                    E(f"{side}: butuh title + 2–{hi_pts} points")
                if len(o.get("title", "")) > 28:
                    E(f"{side}.title > 28 karakter")
                pmax = 36 if (P and CAPS) else 60
                for p in o.get("points", []):
                    p = p.get("text", "") if isinstance(p, dict) else str(p)
                    if not p:
                        E(f"{side}: point butuh text")
                    if len(p) > pmax:
                        E(f"{side}: point > {pmax} karakter: '{p[:30]}…'")
        if lay == "quote":
            if not sc.get("text"):
                E("quote butuh `text`")
            elif len(sc["text"]) > (110 if P else 140):
                E(f"quote text > {110 if P else 140} karakter")
        if lay == "split":
            v = sc.get("visual") or {}
            if v.get("type", "icon") not in ("icon", "image", "code", "phone", "clip"):
                E("visual.type: icon | image | code | phone | clip")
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
        if tokens and lay in ("bullets", "steps", "stats", "timeline", "bars", "outro", "split", "kinetic", "demo", "donut", "clip"):
            miss = [j + 1 for j, it in enumerate(items) if "cue" not in it and not (lay == "kinetic" and j == 0)]
            if miss:
                W(f"item {miss} tanpa cue → waktunya ditebak rata. Tambahkan [[cue]] di narasi agar tepat dengan suara")
        if lay == "line" and tokens and not any("cue" in it for it in items):
            W("grafik garis tanpa cue → beri [[cue]] minimal di titik yang disebut narasi (titik lain mengisi sendiri di antaranya)")
        if lay == "compare" and tokens:
            for side in ("left", "right"):
                if "cue" not in (sc.get(side) or {}):
                    W(f"{side} tanpa cue")
    return errs, warns
