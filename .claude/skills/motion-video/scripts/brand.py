#!/usr/bin/env python3
"""brand.py — baca identitas visual dari PROYEK USER (bukan dikarang).

  python3 brand.py <folder-proyek-user> [--json out.json]

Memindai kode proyek (CSS/SCSS variables, Tailwind v3/v4, shadcn, theme.ts/colors.ts, design tokens JSON,
Flutter, Android colors.xml, HTML) untuk:
  • palet per tema: bg / surface / surface2 / line / text / muted / accent  (light dan/atau dark)
  • apakah proyek punya DUA tema (→ skill WAJIB bertanya dark atau light)
  • font (nama keluarga + file lokal bila ada)
  • kandidat logo
  • gradasi di brand (diratakan → warna solid dominan, karena video wajib flat)
Setiap nilai disertai bukti file:baris. Yang tidak ditemukan diturunkan dari warna yang ada dan ditandai "turunan".
"""
import colorsys
import json
import math
import os
import re
import sys

SKIP_DIRS = {"node_modules", ".git", "dist", "build", ".next", "out", "vendor", "Pods", ".dart_tool", ".gradle", "coverage",
             ".venv", "venv", "__pycache__", ".turbo", ".cache", ".svelte-kit", ".nuxt", "target", "bin", "obj", "storybook-static"}
TEXT_EXT = {".css", ".scss", ".sass", ".less", ".pcss", ".js", ".ts", ".jsx", ".tsx", ".mjs", ".cjs", ".json", ".xml", ".dart",
            ".vue", ".svelte", ".html", ".astro", ".kt", ".swift", ".yaml", ".yml"}
ROLES = ["bg", "surface", "surface2", "line", "text", "muted", "accent"]

# nama token → peran (urutan = prioritas; dicocokkan pada nama yang sudah dinormalisasi)
ROLE_NAMES = {
    "bg": ["background", "bg", "body-bg", "bg-color", "background-color", "page", "canvas", "base", "body", "app-bg", "backgroundcolor", "scaffoldbackgroundcolor", "windowbackground"],
    "surface": ["card", "surface", "paper", "panel", "popover", "container", "bg-card", "surface-1", "cardcolor", "surface-container"],
    "surface2": ["muted", "secondary", "surface-2", "surface2", "elevated", "bg-muted", "subtle", "accent-bg", "surface-variant", "surface-container-high"],
    "line": ["border", "line", "divider", "outline", "stroke", "input", "border-color", "separator", "dividercolor"],
    "text": ["foreground", "text", "fg", "on-background", "on-surface", "body-color", "text-color", "content", "text-primary", "onbackground", "onsurface", "textcolor"],
    "muted": ["muted-foreground", "text-muted", "text-secondary", "secondary-foreground", "subtle-foreground", "placeholder", "text-subtle", "muted-text", "text-2", "text2", "on-surface-variant", "textsecondary"],
    "accent": ["brand", "primary", "brand-primary", "color-brand", "accent", "main", "theme", "tint", "highlight", "colorprimary", "primarycolor", "seedcolor", "ring", "cta"],
}
DARK_HINT = re.compile(r"\.dark\b|data-theme\s*=\s*['\"]?dark|data-mode\s*=\s*['\"]?dark|prefers-color-scheme:\s*dark|\.theme-dark|\[dark\]|:is\(\.dark|night", re.I)
LIGHT_HINT = re.compile(r":root|\bhtml\b|\bbody\b|\.light\b|data-theme\s*=\s*['\"]?light|prefers-color-scheme:\s*light|@theme", re.I)


# ------------------------------------------------------------------ warna
def _clamp(x):
    return max(0.0, min(1.0, x))


def oklch_to_rgb(L, C, H):
    a, b = C * math.cos(math.radians(H)), C * math.sin(math.radians(H))
    l_ = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3
    m_ = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3
    s_ = (L - 0.0894841775 * a - 1.2914855480 * b) ** 3
    r = 4.0767416621 * l_ - 3.3077115913 * m_ + 0.2309699292 * s_
    g = -1.2684380046 * l_ + 2.6097574011 * m_ - 0.3413193965 * s_
    bb = -0.0041960863 * l_ - 0.7034186147 * m_ + 1.7076147010 * s_
    enc = lambda x: 12.92 * x if x <= 0.0031308 else 1.055 * (x ** (1 / 2.4)) - 0.055
    return tuple(_clamp(enc(_clamp(v))) for v in (r, g, bb))


def _num(s, pct_scale=1.0):
    s = s.strip()
    if s.endswith("%"):
        return float(s[:-1]) / 100 * pct_scale
    return float(s)


def parse_color(v):
    """string warna CSS/kode → (r,g,b) 0..1, atau None. Mengembalikan alpha < .5 sebagai None (bukan warna brand)."""
    if v is None:
        return None
    v = str(v).strip().strip("'\"").strip()
    m = re.fullmatch(r"#([0-9a-fA-F]{3,8})", v)
    if m:
        hx = m.group(1)
        if len(hx) in (3, 4):
            hx = "".join(c * 2 for c in hx)
        if len(hx) not in (6, 8):
            return None
        if len(hx) == 8 and int(hx[6:], 16) < 128:
            return None
        return tuple(int(hx[i:i + 2], 16) / 255 for i in (0, 2, 4))
    m = re.fullmatch(r"(?:Color\()?0x([0-9a-fA-F]{8})\)?", v)  # Flutter 0xAARRGGBB
    if m:
        hx = m.group(1)
        return None if int(hx[:2], 16) < 128 else tuple(int(hx[i:i + 2], 16) / 255 for i in (2, 4, 6))
    m = re.fullmatch(r"rgba?\(\s*([\d.]+%?)[\s,]+([\d.]+%?)[\s,]+([\d.]+%?)(?:\s*[,/]\s*([\d.]+%?))?\s*\)", v)
    if m:
        if m.group(4) and _num(m.group(4)) < 0.5:
            return None
        return tuple(_clamp(_num(x, 255) / 255) for x in m.group(1, 2, 3))
    m = re.fullmatch(r"(?:hsla?\()?\s*([\d.]+)(?:deg)?[\s,]+([\d.]+)%[\s,]+([\d.]+)%(?:\s*[,/]\s*([\d.]+%?))?\s*\)?", v)
    if m:  # hsl(...) dan format shadcn "222.2 47.4% 11.2%"
        if m.group(4) and _num(m.group(4)) < 0.5:
            return None
        h, s, l_ = float(m.group(1)) / 360, float(m.group(2)) / 100, float(m.group(3)) / 100
        return colorsys.hls_to_rgb(h, l_, s)
    m = re.fullmatch(r"oklch\(\s*([\d.]+%?)\s+([\d.]+)\s+([\d.]+)(?:deg)?(?:\s*/\s*([\d.]+%?))?\s*\)", v)
    if m:
        if m.group(4) and _num(m.group(4)) < 0.5:
            return None
        L = _num(m.group(1)) if m.group(1).endswith("%") else float(m.group(1))
        return oklch_to_rgb(L, float(m.group(2)), float(m.group(3)))
    return None


def hexc(rgb):
    return "#" + "".join(f"{round(_clamp(c) * 255):02X}" for c in rgb)


def lum(rgb):
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (f(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def sat(rgb):
    return colorsys.rgb_to_hls(*rgb)[2]


def mix(a, b, t):
    return tuple(a[i] * (1 - t) + b[i] * t for i in range(3))


def is_dark(rgb):
    return lum(rgb) < 0.18


# ------------------------------------------------------------------ pemindaian
def norm(name):
    n = name.strip().strip("'\"").lstrip("-").lower()
    n = re.sub(r"^(color|colors|clr|c|tw|theme|md-sys-color|mat|app|ui)[-_.]", "", n)
    n = re.sub(r"[-_.](color|colour|clr)$", "", n)
    return n.replace("_", "-")


def walk(root):
    for dp, dns, fns in os.walk(root):
        dns[:] = [d for d in dns if d not in SKIP_DIRS and not d.startswith(".")]
        for fn in fns:
            yield os.path.join(dp, fn)


class Found:
    def __init__(self):
        self.vars = {"light": {}, "dark": {}}   # nama → (nilai mentah, bukti)
        self.raw = {}                            # semua variabel CSS (untuk resolusi var())
        self.colors = []                         # (rgb, bukti) semua warna literal (untuk frekuensi)
        self.gradients = []
        self.fonts = []                          # (family, bukti)
        self.font_files = []
        self.logos = []
        self.logo_components = []                # Logo.tsx/.vue/.kt: logo asli sering digambar di komponen, bukan file svg
        self.display_fonts = []                  # font khusus judul (--display, --font-heading, h1{font-family})
        self.uses = {}                           # berapa kali var(--x) dipakai di seluruh proyek
        self.dark_signals = []
        self.light_signals = []

    def put(self, scope, name, value, ev):
        n = norm(name)
        self.vars[scope].setdefault(n, (value, ev))


def scan_css(path, text, F, rel):
    # parser kurung kurawal sederhana: lacak tumpukan selector
    stack, buf_start = [], 0
    line_of = lambda pos: text.count("\n", 0, pos) + 1

    def decl_(decl, pos):
        sel = " ".join(stack)
        dark = bool(DARK_HINT.search(sel))
        ev = f"{rel}:{line_of(pos)}"
        dm = re.match(r"(--[\w-]+)\s*:\s*(.+)$", decl, re.S)
        if dm:
            name, val = dm.group(1), dm.group(2).strip()
            scope = "dark" if dark else "light"
            F.raw.setdefault(scope, {})[name] = val
            if dark:
                F.dark_signals.append(ev)
            if "gradient" in val:
                F.gradients.append((val[:80], ev))
            if re.match(r"--(?:font-)?(heading|headings|display|title)(-font)?$", name) and re.match(r"['\"]?[A-Za-z][\w ]+['\"]?\s*(,|$)", val):
                F.display_fonts.append((val.split(",")[0].strip().strip("'\""), ev))
                return
            if re.match(r"--font-(sans|body|base|primary)$", name) or name in ("--font", "--font-family"):
                F.fonts.append((val.split(",")[0].strip().strip("'\""), ev))
            F.put(scope, name, val, ev)
            return
        pm = re.match(r"(background(?:-color|-image)?|color|border-color|font-family)\s*:\s*(.+)$", decl, re.S)
        if pm:
            prop, val = pm.groups()
            # hanya bila elemen yang DITUJU memang halaman: ":root[data-theme=dark] .btn" bukan latar halaman
            targets = [re.split(r"[\s>+~]+", x.strip())[-1] for x in (stack[-1] if stack else "").split(",")]
            root_sel = any(re.match(r"(html|body|:root)(?![\w-])", x) for x in targets)
            if prop == "font-family" and any(re.match(r"h1(?![\w-])", x) for x in targets) and "var(" not in val:
                F.display_fonts.append((val.split(",")[0].strip().strip("'\""), ev))
            if prop == "font-family" and root_sel:
                F.fonts.append((val.split(",")[0].strip().strip("'\""), ev))
            if "gradient" in val:
                F.gradients.append((val[:80], ev))
            if root_sel and prop.startswith("background"):
                F.put("dark" if dark else "light", "background", val, ev)
            if root_sel and prop == "color":
                F.put("dark" if dark else "light", "foreground", val, ev)

    for m in re.finditer(r"[{};]", text):
        ch = m.group(0)
        if ch == "{":
            stack.append(text[buf_start:m.start()].strip().split(";")[-1].strip())
        else:
            d = text[buf_start:m.start()].strip()
            if d:
                decl_(d, m.start())
            if ch == "}" and stack:
                stack.pop()
        buf_start = m.end()
    for m in re.finditer(r"@font-face\s*{([^}]*)}", text):
        fam = re.search(r"font-family\s*:\s*['\"]?([^;'\"]+)", m.group(1))
        src = re.findall(r"url\(['\"]?([^)'\"]+)", m.group(1))
        for s in src:
            p = os.path.normpath(os.path.join(os.path.dirname(path), s.split("?")[0]))
            if os.path.exists(p) and fam:
                wt = re.search(r"font-weight\s*:\s*(\d+)", m.group(1))
                F.font_files.append((fam.group(1).strip(), wt.group(1) if wt else "400", p))
    for m in re.finditer(r"fonts\.googleapis\.com/css2?\?family=([A-Za-z+ ]+)", text):
        F.fonts.append((m.group(1).replace("+", " "), f"{rel}:{line_of(m.start())}"))


def scan_objlike(text, F, rel, scope_hint=None):
    """JS/TS/JSON/Dart: pasangan `kunci: 'warna'` dengan jejak objek induk (primary: {500: '#..'})."""
    stack = []
    line = 1
    for tok in re.finditer(r"([\w$'\"-]+)\s*[:=]\s*(\{|\(|['\"`]?[^,;\n}]+)|\}|\n", text):
        s = tok.group(0)
        if s == "\n":
            line += 1
            continue
        if s == "}":
            if stack:
                stack.pop()
            continue
        key, val = tok.group(1).strip("'\"`"), tok.group(2).strip()
        if val == "{":
            stack.append(key)
            continue
        if val == "(":
            continue
        val = val.strip().rstrip(")").strip("'\"`") if not val.startswith(("Color(", "rgb", "hsl", "oklch")) else val.strip("'\"`")
        rgb = parse_color(val)
        if not rgb:
            continue
        path = [k for k in stack if k.lower() not in ("theme", "extend", "colors", "color", "palette", "tokens", "export", "default", "module")]
        dark = any(re.search(r"dark|night", k, re.I) for k in stack) or re.search(r"dark|night", key, re.I)
        scope = scope_hint or ("dark" if dark else "light")
        # primary: {500: '#..', DEFAULT: '#..'} → "primary" untuk DEFAULT/500/600
        name = key
        if path and (key.upper() == "DEFAULT" or re.fullmatch(r"\d{2,3}", key)):
            name = path[-1] if key.upper() == "DEFAULT" or key in ("500", "600") else f"{path[-1]}-{key}"
        elif path and path[-1].lower() not in ("light", "dark"):
            name = f"{path[-1]}-{key}" if norm(key) not in sum(ROLE_NAMES.values(), []) else key
        F.put(scope, name, val, f"{rel}:{line}")
        F.colors.append((rgb, f"{rel}:{line}"))


MATERIAL = {"primary": "primary", "background": "background", "surface": "surface", "surfacecontainer": "card", "surfacevariant": "surface-variant",
            "surfacecontainerhigh": "surface-container-high", "onsurfacevariant": "on-surface-variant", "outline": "outline", "onbackground": "on-background", "onsurface": "on-surface"}


def scan_compose(text, F, rel):
    """Jetpack Compose: darkColorScheme(primary = Brand.Volt, …) — nilai boleh merujuk `val Volt = Color(0x…)`. -> True bila ada."""
    defs = {m.group(1): m.group(2) for m in re.finditer(r"val\s+(\w+)\s*(?::\s*Color\s*)?=\s*(Color\(0x[0-9A-Fa-f]{8}\))", text)}
    found = False
    for m in re.finditer(r"\b(dark|light)ColorScheme\s*\(", text):
        depth, i = 1, m.end()
        while i < len(text) and depth:
            depth += {"(": 1, ")": -1}.get(text[i], 0)
            i += 1
        for kv in re.finditer(r"(\w+)\s*=\s*(Color\(0x[0-9A-Fa-f]{8}\)|[\w.]+)", text[m.end():i]):
            role, v = MATERIAL.get(kv.group(1).lower()), kv.group(2)
            v = v if v.startswith("Color(") else defs.get(v.split(".")[-1])
            if role and v and parse_color(v):
                F.put(m.group(1), role, v, f"{rel}:{text.count(chr(10), 0, m.end() + kv.start()) + 1}")
                found = True
        if m.group(1) == "dark":
            F.dark_signals.append(rel)
    return found


def scan(root):
    F = Found()
    for p in walk(root):
        rel = os.path.relpath(p, root)
        ext = os.path.splitext(p)[1].lower()
        low = os.path.basename(p).lower()
        if ext in (".svg", ".png", ".webp", ".jpg") and re.search(r"logo|brand|wordmark|logotype", low):
            F.logos.append(p)
        elif ext in (".svg", ".png") and re.search(r"^(favicon|icon|app-icon|apple-touch-icon|ic_launcher)", low):
            F.logos.append(p)
        if ext in (".ttf", ".otf", ".woff2", ".woff"):
            F.font_files.append((None, None, p))
        if ext not in TEXT_EXT:
            continue
        try:
            if os.path.getsize(p) > 1_500_000:
                continue
            text = open(p, encoding="utf-8", errors="ignore").read()
        except OSError:
            continue
        for m in re.finditer(r"var\(\s*(--[\w-]+)", text):
            F.uses[m.group(1)] = F.uses.get(m.group(1), 0) + 1
        if re.fullmatch(r"(brand|app)?-?(logo|wordmark)(mark|type)?\.(tsx|jsx|vue|svelte|kt|astro)", low):
            F.logo_components.append(p)
        if ext == ".kt" and "ColorScheme" in text and scan_compose(text, F, rel):
            continue
        if ext == ".json" and low in ("package-lock.json", "yarn.lock", "composer.lock", "tsconfig.json"):
            continue
        if ext in (".css", ".scss", ".sass", ".less", ".pcss"):
            scan_css(p, text, F, rel)
        elif ext in (".html", ".vue", ".svelte", ".astro"):
            for blk in re.findall(r"<style[^>]*>(.*?)</style>", text, re.S):
                scan_css(p, blk, F, rel)
            for m in re.finditer(r"fonts\.googleapis\.com/css2?\?family=([A-Za-z+ ]+)", text):
                F.fonts.append((m.group(1).replace("+", " "), rel))
        elif ext == ".xml":
            night = "values-night" in p or "-night" in p
            for m in re.finditer(r'<color\s+name="([^"]+)"\s*>\s*([^<]+)<', text):
                v = m.group(2).strip()
                if re.fullmatch(r"#[0-9a-fA-F]{8}", v):
                    v = "#" + v[3:] if int(v[1:3], 16) >= 128 else None
                if v:
                    F.put("dark" if night else "light", m.group(1), v, f"{rel}")
            if night:
                F.dark_signals.append(rel)
        else:
            if ext == ".dart":
                if re.search(r"darkTheme\s*:|Brightness\.dark|ThemeMode\.dark", text):
                    F.dark_signals.append(rel)
                for m in re.finditer(r"family\s*:\s*['\"]([^'\"]+)", text):
                    F.fonts.append((m.group(1), rel))
                for m in re.finditer(r"fontFamily\s*:\s*['\"]([^'\"]+)", text):
                    F.fonts.append((m.group(1), rel))
            if ext in (".js", ".ts", ".mjs", ".cjs", ".jsx", ".tsx"):
                if re.search(r"darkMode\s*:", text) and "tailwind" in low:
                    F.dark_signals.append(rel + " (tailwind darkMode)")
                for m in re.finditer(r"from\s+['\"]next/font/google['\"]", text):
                    imp = re.search(r"import\s*{([^}]+)}\s*from\s*['\"]next/font/google", text)
                    if imp:
                        for f in imp.group(1).split(","):
                            f = f.strip().split(" as ")[0].strip()
                            if f:
                                F.fonts.append((f.replace("_", " "), rel))
                fm = re.search(r"fontFamily\s*:\s*{[^}]*?sans\s*:\s*\[\s*['\"]([^'\"]+)", text, re.S)
                if fm:
                    F.fonts.append((fm.group(1), rel))
            if ext == ".yaml" or ext == ".yml":
                for m in re.finditer(r"family\s*:\s*([A-Za-z][\w ]+)", text):
                    F.fonts.append((m.group(1).strip(), rel))
            scan_objlike(text, F, rel)
    return F


# ------------------------------------------------------------------ resolusi & penurunan
def resolve(F, scope, val, depth=0):
    m = re.fullmatch(r"\s*var\(\s*(--[\w-]+)\s*(?:,\s*(.+))?\)\s*", val or "")
    if m and depth < 6:
        nxt = F.raw.get(scope, {}).get(m.group(1)) or F.raw.get("light", {}).get(m.group(1)) or m.group(2)
        return resolve(F, scope, nxt, depth + 1)
    if val and "gradient" in val:  # gradasi → warna solid pertama (video wajib flat)
        cs = re.findall(r"#[0-9a-fA-F]{3,8}|rgba?\([^)]*\)|hsla?\([^)]*\)|oklch\([^)]*\)", val)
        return parse_color(cs[0]) if cs else None
    if val and re.match(r"\s*hsl\(\s*var\(", val):  # hsl(var(--primary)) gaya shadcn
        mm = re.search(r"var\(\s*(--[\w-]+)", val)
        return resolve(F, scope, F.raw.get(scope, {}).get(mm.group(1)) or F.raw.get("light", {}).get(mm.group(1)), depth + 1)
    return parse_color(val)


def pick(F, scope, role):
    vars_ = F.vars[scope]
    for want in ROLE_NAMES[role]:
        for n, (val, ev) in vars_.items():
            if n == want or n.endswith("-" + want) and role != "accent" or (role == "accent" and n in (want, want + "-500", want + "-600", "brand-" + want)):
                if role in ("surface2",) and n.endswith("foreground"):
                    continue
                rgb = resolve(F, scope, val)
                if rgb and role == "surface2":  # permukaan = dekat dengan latar; "secondary" sering justru warna teks/tombol
                    bg = pick(F, scope, "bg")
                    if bg and contrast(rgb, bg[0]) > 2.5:
                        continue
                if rgb:
                    return rgb, ev, n
    return None


SEMANTIC = r"destructive|danger|error|warn|success|chart|info|heart|zone|star|text|ink|soft|shadow"


def most_used_brand(F, scope):
    """Proyek tanpa token bernama accent/primary (mis. --volt): variabel berwarna yang PALING BANYAK dipakai = warna brand."""
    best = None
    for n, val in {**F.raw.get("light", {}), **F.raw.get(scope, {})}.items():
        c, k = resolve(F, scope, val), F.uses.get(n, 0)
        if c and k >= 3 and sat(c) >= 0.35 and lum(c) > 0.03 and not re.search(SEMANTIC, n) and (not best or k > best[1]):
            best = (c, k, n)
    return (best[0], f"{best[2]} (variabel berwarna paling sering dipakai, {best[1]}×)") if best else None


def build_theme(F, scope, accent_hint=None):
    t, ev = {}, {}
    for r in ROLES:
        got = pick(F, scope, r)
        if got:
            t[r], ev[r] = got[0], f"{got[2]} @ {got[1]}"
    # aksen harus berwarna (bukan hitam/putih/abu): shadcn "primary" sering hampir hitam
    if "accent" in t and sat(t["accent"]) < 0.18:
        cands = [(n, resolve(F, scope, v), e) for n, (v, e) in F.vars[scope].items()]
        cands = [(n, c, e) for n, c, e in cands if c and sat(c) >= 0.35 and 0.12 < lum(c) < 0.75
                 and not re.search(r"destructive|danger|error|warning|success|red|green|chart|info", n)]
        pref = [x for x in cands if re.search(r"brand|primary|accent|ring|main", x[0])]
        if pref or cands:
            n, c, e = (pref or cands)[0]
            ev["accent"] = f"{n} @ {e} (primary '{hexc(t['accent'])}' monokrom → pakai warna brand berwarna)"
            t["accent"] = c
    if "accent" not in t:
        got = most_used_brand(F, scope)
        if got:
            t["accent"], ev["accent"] = got
    # warna brand terlalu samar di latar tema ini → pakai versi terbaca yang SUDAH dibuat proyek sendiri (mis. --accent-text)
    if "accent" in t and "bg" in t and contrast(t["accent"], t["bg"]) < 2.2:
        for n, (v, e) in F.vars[scope].items():
            c = resolve(F, scope, v)
            if c and sat(c) >= 0.35 and re.search(r"accent|brand|primary|link", n) and contrast(c, t["bg"]) >= 3:
                ev["accent"] = f"{n} @ {e} (versi terbaca dari {hexc(t['accent'])} untuk tema ini, buatan proyek)"
                t["accent"] = c
                break
    if "accent" not in t and accent_hint:
        t["accent"], ev["accent"] = accent_hint
    return t, ev


def brand_fill(F, scope, t):
    """Tema terang sering memakai dua peran: aksen TEKS yang gelap dan warna BIDANG brand yang terang (tombol, stabilo).
    -> warna bidang bila serumpun dengan aksen tapi terlalu terang untuk teks; selain itu None (aksen dipakai untuk keduanya)."""
    got = most_used_brand(F, scope)
    if not got or "accent" not in t or "bg" not in t:
        return None
    h = lambda c: colorsys.rgb_to_hls(*c)[0] * 360
    gap = abs(h(got[0]) - h(t["accent"]))
    if min(gap, 360 - gap) <= 25 and contrast(got[0], t["bg"]) < 2.2 and contrast(t["accent"], t["bg"]) >= 3:
        return got
    return None


def complete(t, ev, dark):
    """isi peran yang kosong dari warna yang ada (ditandai 'turunan'), lalu jaga kontras."""
    if "bg" not in t:
        t["bg"] = parse_color("#0B1020" if dark else "#F5F7FC")
        ev["bg"] = "turunan (tidak ditemukan di proyek)"
    if "text" not in t:
        t["text"] = parse_color("#F4F6FF" if is_dark(t["bg"]) else "#0B1226")
        ev["text"] = "turunan"
    bg, tx = t["bg"], t["text"]
    for r, k in (("surface", .05), ("surface2", .10), ("line", .16)):
        if r not in t:
            t[r], ev[r] = mix(bg, tx, k), "turunan"
    if "muted" not in t:
        t["muted"], ev["muted"] = mix(tx, bg, .36), "turunan"
    notes = []
    # muted harus terbaca (≥ 4.5:1)
    k = 0
    while contrast(t["muted"], bg) < 4.5 and k < 20:
        t["muted"] = mix(t["muted"], tx, .15)
        k += 1
    if k:
        notes.append(f"muted digeser mendekati warna teks agar kontras ≥ 4.5:1 → {hexc(t['muted'])}")
    if "accent" not in t:
        t["accent"], ev["accent"] = parse_color("#5B8CFF"), "BAWAAN SKILL (proyek tidak punya warna brand) — konfirmasi ke user"
    # aksen sebagai isi (bar, badge) harus ≥ 3:1 terhadap latar
    # warna brand TIDAK diubah, kecuali nyaris tak terlihat di latar (< 2:1, mis. kuning di putih)
    a0, k = t["accent"], 0
    while contrast(t["accent"], bg) < 2.2 and k < 20:
        t["accent"] = mix(t["accent"], tx, .1)
        k += 1
    if k:
        notes.append(f"aksen {hexc(a0)} hampir tak terlihat di latar ini → {hexc(t['accent'])} (shade terdekat). Konfirmasi ke user")
    elif contrast(a0, bg) < 3:
        notes.append(f"aksen {hexc(a0)} kontrasnya {contrast(a0, bg):.1f}:1 di latar ini — tetap dipakai (warna brand), kata sorot dibuat tebal")
    return t, notes


def scan_shape(root):
    """Bentuk sudut komponen: --radius/--radius-* (token) > border-radius & BorderRadius.circular yang paling sering.
    -> ("sharp"|"soft"|"rounded", bukti) atau (None, None). Pil/lingkaran (≥ 40px, %, 9999) tidak dihitung."""
    px = lambda n, u: float(n) * (16 if u in ("rem", "em") else 1)
    token, freq = [], {}
    for p in walk(root):
        if not p.endswith((".css", ".scss", ".less", ".html", ".vue", ".svelte", ".dart", ".js", ".ts", ".jsx", ".tsx")) or os.path.getsize(p) > 600_000:
            continue
        rel = os.path.relpath(p, root)
        text = open(p, encoding="utf-8", errors="ignore").read()
        at = lambda m: f"{rel}:{text.count(chr(10), 0, m.start()) + 1}"
        for m in re.finditer(r"--(radius|rounded|border-radius)(-(?:md|lg|card|base|default))?\s*:\s*([\d.]+)(px|rem|em)?\s*(?=[;}])", text):
            token.append((0 if not m.group(2) else 1, px(m.group(3), m.group(4)), at(m)))
        for m in re.finditer(r"(?:border-radius\s*:|borderRadius\s*:|BorderRadius\.circular\()\s*['\"]?([\d.]+)(px|rem|em)?(?=[;,'\")}\s])", text):
            v = px(m.group(1), m.group(2))
            if v < 40:
                freq.setdefault(v, [0, at(m)])[0] += 1
    if token:
        _, v, ev = min(token)
    elif freq:
        v, (_, ev) = max(freq.items(), key=lambda kv: kv[1][0])
    else:
        return None, None
    return ("sharp" if v <= 3 else "soft" if v <= 9 else "rounded"), f"{v:g}px @ {ev}"


def analyze(root):
    F = scan(root)
    out = {"source": os.path.abspath(root), "themes": {}, "evidence": {}, "notes": [], "gradientsFlattened": F.gradients[:6]}
    has = {}
    for scope in ("light", "dark"):
        t, ev = build_theme(F, scope)
        core = {k for k in t if k in ("bg", "text", "accent", "surface")}
        has[scope] = len(core) >= 2 or (scope == "dark" and bool(F.dark_signals) and len(t) >= 1)
        out["evidence"][scope] = ev
        out[f"_{scope}"] = t
    if has["light"] and not has["dark"] and F.dark_signals:
        has["dark"] = True
        out["notes"].append(f"proyek punya mode gelap ({F.dark_signals[0]}) tapi warnanya tidak terbaca lengkap → palet dark sebagian turunan")
    # warna latar menentukan tema sebenarnya (proyek dengan :root gelap = tema dark)
    if has["light"] and not has["dark"] and "bg" in out["_light"] and is_dark(out["_light"]["bg"]):
        out["_dark"], out["evidence"]["dark"], has = out["_light"], out["evidence"]["light"], {"light": False, "dark": True}
    # aksen brand berlaku lintas tema bila satu tema tidak punya
    acc = out["_light"].get("accent") or out["_dark"].get("accent")
    acc_ev = out["evidence"]["light"].get("accent") or out["evidence"]["dark"].get("accent")
    if not acc and F.colors:  # tidak ada nama token: warna berwarna paling sering dipakai
        freq = {}
        for c, e in F.colors:
            if sat(c) >= 0.35 and 0.05 < lum(c) < 0.93:
                freq.setdefault(hexc(c), [0, e])[0] += 1
        if freq:
            hx, (n, e) = max(freq.items(), key=lambda x: x[1][0])
            acc, acc_ev = parse_color(hx), f"warna berwarna paling sering ({n}×) @ {e}"
    for scope in ("light", "dark"):
        t, ev = out.pop(f"_{scope}"), out["evidence"][scope]
        if "accent" not in t and acc:
            t["accent"], ev["accent"] = acc, acc_ev
        t, notes = complete(dict(t), ev, scope == "dark")
        out["themes"][scope] = {r: hexc(t[r]) for r in ROLES}
        bf = brand_fill(F, scope, t)
        if bf:
            out["themes"][scope]["fill"], ev["fill"] = hexc(bf[0]), bf[1]
        out["notes"] += [f"[{scope}] {n}" for n in notes]
    out["hasLight"], out["hasDark"] = has["light"], has["dark"]
    out["askTheme"] = has["light"] and has["dark"]
    out["defaultTheme"] = "dark" if (has["dark"] and not has["light"]) else ("light" if has["light"] and not has["dark"] else None)
    # font
    fams = [f for f, _ in F.fonts if f and not re.search(r"var\(|inherit|system-ui|sans-serif|serif|monospace|-apple", f, re.I)]
    fam = max(set(fams), key=fams.count) if fams else None
    files = {}
    if fam:
        key = re.sub(r"\W", "", fam).lower()
        for f_fam, w, p in F.font_files:
            base = os.path.basename(p).lower()
            if (f_fam and re.sub(r"\W", "", f_fam).lower() == key) or key in re.sub(r"\W", "", base):
                wt = w or next((v for k_, v in (("black", "900"), ("extrabold", "800"), ("semibold", "600"), ("bold", "700"), ("medium", "500"), ("regular", "400"), ("light", "300")) if k_ in base), "400")
                if not p.endswith(".woff") or wt not in files:
                    files.setdefault(wt, p)
    out["font"] = {"family": fam, "files": files, "evidence": [e for f, e in F.fonts if f == fam][:3]}
    disp = [f for f, _ in F.display_fonts if f and not re.search(r"var\(|inherit|system-ui|sans-serif|serif|monospace", f, re.I)]
    df = max(set(disp), key=disp.count) if disp else None
    if df and df != fam:
        key = re.sub(r"\W", "", df).lower()
        fl = {}
        for f_fam, w, p in F.font_files:
            base = os.path.basename(p).lower()
            if (f_fam and re.sub(r"\W", "", f_fam).lower() == key) or key in re.sub(r"\W", "", base):
                fl.setdefault(w or next((v for k_, v in (("extrabold", "800"), ("semibold", "600"), ("bold", "700")) if k_ in base), "400"), p)
        out["fontDisplay"] = {"family": df, "files": fl, "evidence": [e for f, e in F.display_fonts if f == df][:2]}
    out["logoComponents"] = sorted(F.logo_components)[:4]
    if F.logo_components:
        out["notes"].append(f"logo digambar di komponen {os.path.relpath(out['logoComponents'][0], root)} — file yang ditemukan mungkin hanya favicon. "
                            "Bandingkan, lalu salin path SVG asli ke assets/logo.svg (jangan digambar ulang)")
    out["shape"], out["shapeEvidence"] = scan_shape(root)
    # logo: svg > png, 'logo' > 'icon', yang paling dangkal
    def score(p):
        b = os.path.basename(p).lower()
        return (0 if "logo" in b or "brand" in b else 1, 0 if p.endswith(".svg") else 1, p.count(os.sep))
    logos = sorted(set(F.logos), key=score)
    out["logos"] = logos[:6]
    out["logoGradient"] = [p for p in logos[:3] if p.endswith(".svg") and re.search(r"<(linear|radial)Gradient", open(p, errors="ignore").read())]
    if F.gradients:
        out["notes"].append(f"brand memakai {len(F.gradients)} gradasi → di video diratakan ke warna solid (wajib flat)")
    if out["logoGradient"]:
        out["notes"].append("logo SVG mengandung gradasi — minta versi flat/monokrom ke user, atau pakai apa adanya dengan izin user")
    if not has["light"] and not has["dark"]:
        out["notes"].append("token warna proyek tidak ditemukan — TANYAKAN warna brand/logo ke user (jangan dikarang)")
    return out


def report(o):
    L = []
    L.append(f"IDENTITAS PROYEK  ← {o['source']}")
    L.append(f"  tema ditemukan : {'light ' if o['hasLight'] else ''}{'dark' if o['hasDark'] else ''}".rstrip() or "  tema ditemukan : (tidak ada)")
    if o["askTheme"]:
        L.append("  ➜ proyek punya DUA tema → WAJIB tanya user: video tema DARK atau LIGHT?")
    elif o["defaultTheme"]:
        L.append(f"  ➜ proyek hanya punya tema {o['defaultTheme'].upper()} → pakai itu (sebutkan ke user)")
    for sc in ("light", "dark"):
        if not o["hasLight" if sc == "light" else "hasDark"]:
            continue
        L.append(f"  palet {sc}:")
        for r in ROLES + (["fill"] if o["themes"][sc].get("fill") else []):
            L.append(f"    {r:<9}{o['themes'][sc][r]}   {o['evidence'][sc].get(r, 'turunan')}")
    f = o["font"]
    L.append(f"  font           : {f['family'] or '(tidak ditemukan → Motion Sans/Inter bawaan)'}"
             + (f"  file: {', '.join(f'{w}:{os.path.basename(p)}' for w, p in sorted(f['files'].items()))}" if f["files"] else ("  (tanpa file lokal)" if f["family"] else "")))
    if o.get("fontDisplay"):
        L.append(f"  font judul     : {o['fontDisplay']['family']}  ({', '.join(o['fontDisplay']['evidence'])})")
    L.append(f"  bentuk sudut   : {o['shape'] + '  (' + o['shapeEvidence'] + ')' if o.get('shape') else '(tidak ditemukan → rounded)'}")
    L.append(f"  logo kandidat  : {', '.join(os.path.relpath(p, o['source']) for p in o['logos'][:4]) or '(tidak ada — minta ke user)'}")
    for n in o["notes"]:
        L.append(f"  ⚠ {n}")
    return "\n".join(L)


# ------------------------------------------------------------------ Google Fonts (bila proyek memakai font Google tanpa file lokal)
def fetch_google_font(family, dest, weights=("500", "600", "700")):
    import urllib.request
    ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    got = {}
    os.makedirs(dest, exist_ok=True)
    for w in weights:
        url = f"https://fonts.googleapis.com/css2?family={family.replace(' ', '+')}:wght@{w}&display=swap"
        try:
            css = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": ua}), timeout=20).read().decode()
        except Exception:
            continue
        blocks = re.findall(r"/\*\s*([\w-]+)\s*\*/\s*@font-face\s*{([^}]*)}", css) or [("latin", b) for b in re.findall(r"@font-face\s*{([^}]*)}", css)]
        blk = next((b for sub, b in blocks if sub == "latin"), blocks[0][1] if blocks else None)
        m = blk and re.search(r"url\((https://[^)]+)\)", blk)
        if not m:
            continue
        out = os.path.join(dest, f"{re.sub(r'\W', '', family)}-{w}.woff2")
        try:
            open(out, "wb").write(urllib.request.urlopen(m.group(1), timeout=30).read())
            got[w] = out
        except Exception:
            pass
    return got


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    o = analyze(sys.argv[1])
    print(report(o))
    if "--json" in sys.argv:
        json.dump(o, open(sys.argv[sys.argv.index("--json") + 1], "w"), indent=1, ensure_ascii=False)
