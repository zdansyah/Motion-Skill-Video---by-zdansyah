"""Efek suara (pure Python, tanpa dependensi). Sedikit dan tepat: tiap bunyi punya penyebab yang terlihat di layar.

  whoosh  pergantian scene; karakternya mengikuti jenis transisi, 3 versi bergiliran. `fade`/`none` = tanpa bunyi.
  pop     HANYA momen penting: angka stat, chip ajakan, badge, sisi pilihan di `compare`, kata sorot teks kinetik; 3 nada bergiliran.
  klik    ketukan kursor di layout `demo`.
Kartu, langkah, dan poin biasa sengaja tanpa bunyi: bunyi di setiap elemen terdengar seperti template.
"""
import array
import math
import random

SR = 48000
LAG = 1 / 30  # bunyi satu frame setelah gambarnya: cahaya tiba lebih dulu, bunyi yang mendahului terasa salah
#          (durasi, keras, kutub filter rendah, tambahan di puncak, letak puncak)
WHOOSH = {"slide": (0.42, 0.20, 0.05, 0.45, 0.45), "wipe": (0.62, 0.26, 0.02, 0.28, 0.55),
          "zoom": (0.55, 0.22, 0.03, 0.60, 0.72), "morph": (0.60, 0.15, 0.02, 0.20, 0.60)}


def _pop(take, vol=0.28):
    n, out, ph = int(0.20 * SR), array.array("h"), 0.0
    base, sweep, decay = ((520, 380, 24), (610, 300, 28), (450, 420, 22))[take]
    for i in range(n):
        t = i / SR
        ph += 2 * math.pi * (base + sweep * math.exp(-t * 38)) / SR
        out.append(int(32767 * vol * math.sin(ph) * math.exp(-t * decay) * min(1.0, i / 90)))
    return out


def _click(take, vol=0.5):
    """Dua ketukan sangat pendek (tekan-lepas) dari derau tersaring."""
    rnd, n, out, lp = random.Random(90 + take), int(0.11 * SR), array.array("h"), 0.0
    for i in range(n):
        t = i / SR
        env = math.exp(-t * 420) + (0.55 * math.exp(-(t - 0.07) * 520) if t >= 0.07 else 0)
        lp += (0.34 + 0.06 * take) * (rnd.uniform(-1, 1) - lp)
        out.append(int(32767 * vol * lp * env))
    return out


def _whoosh(kind, take):
    dur, vol, lo, hi, peak = WHOOSH[kind]
    dur *= (1.0, 0.9, 1.12)[take]
    hi *= (1.0, 1.2, 0.85)[take]
    rnd, n, out, lp = random.Random(7 + take), int(dur * SR), array.array("h"), 0.0
    for i in range(n):
        p = i / n
        q = 0.5 * p / peak if p < peak else 0.5 + 0.5 * (p - peak) / (1 - peak)  # puncak tidak selalu di tengah
        s = math.sin(math.pi * q)
        lp += (lo + hi * s * s) * (rnd.uniform(-1, 1) - lp)
        out.append(int(32767 * vol * lp * s ** 1.5 * 2.2))
    return out


def events(scenes):
    """-> [(detik, jenis)] urut waktu."""
    ev = []
    for i, sc in enumerate(scenes):
        t0, lay, its = sc["start"], sc["layout"], [x for x in sc.get("items") or [] if isinstance(x, dict)]
        tr = sc.get("transition") or {}
        if i and tr.get("type") in WHOOSH:
            ev.append((t0 - tr["dur"] / 2, tr["type"]))
        pops = []
        if lay in ("stats", "outro"):
            pops = [x["at"] for x in its if "at" in x]
        elif lay == "compare":
            pops = [(sc.get("right") or {}).get("at")]
        elif lay == "split":
            pops = [(sc.get("visual") or {}).get("badgeAt")]
        elif lay == "kinetic":
            for x in its:
                ws = str(x.get("text", "")).split()
                k = next((j for j, w in enumerate(ws) if w.startswith("*")), None)
                if k is not None and k < len(x.get("wordAt") or []):
                    pops.append(x["wordAt"][k])
        ev += [(t0 + p + LAG, "pop") for p in pops if p is not None]
        ev += [(t0 + x["clickAt"] + LAG, "click") for x in its if "clickAt" in x]
    ev.sort()
    out = []
    for t, k in ev:  # pop yang berdempetan → cukup satu
        if k == "pop" and any(kk == "pop" and t - tt < 0.25 for tt, kk in out[-2:]):
            continue
        out.append((t, k))
    return out


def build(path, total, scenes):
    """scenes: list timeline scene. Tulis WAV mono 48k sepanjang total detik. Return jumlah bunyi."""
    import wave
    n = int(round(total * SR))
    buf, takes, used = array.array("h", [0] * n), {}, {}
    evs = events(scenes)
    for t, kind in evs:
        k = used.get(kind, 0)
        used[kind] = k + 1
        key = (kind, k % 3)
        if key not in takes:
            takes[key] = _pop(key[1]) if kind == "pop" else _click(key[1]) if kind == "click" else _whoosh(*key)
        s, i = takes[key], int(t * SR)
        if 0 <= i < n:
            for j in range(min(len(s), n - i)):
                v = buf[i + j] + s[j]
                buf[i + j] = 32767 if v > 32767 else -32768 if v < -32768 else v
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(buf.tobytes())
    return len(evs)
