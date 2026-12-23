"""Efek suara minimalis (pure Python, tanpa dependensi). Bunyi mengikuti AKSI di layar:
pop = elemen muncul · klik = kursor menekan · ketikan = huruf diketik · whoosh = layar benar-benar bergeser (wipe/push).
Ditaruh PERSIS di waktu visualnya (timeline.json), jadi tidak mungkin meleset dari animasi."""
import array
import math
import random

SR = 48000


def _tone(dur, vol, f0, df, kf, decay, noise=0.0, seed=1):
    n, rnd = int(dur * SR), random.Random(seed)
    out, ph = array.array("h", [0] * n), 0.0
    for i in range(n):
        t = i / SR
        ph += 2 * math.pi * (f0 + df * math.exp(-t * kf)) / SR
        out[i] = int(32767 * vol * ((1 - noise) * math.sin(ph) + noise * rnd.uniform(-1, 1)) * math.exp(-t * decay) * min(1.0, i / 90))
    return out


def _whoosh(vol=0.22):
    n = int(0.50 * SR)
    rnd, out, lp = random.Random(7), array.array("h", [0] * n), 0.0
    for i in range(n):
        p = i / n
        a = 0.02 + 0.5 * math.sin(math.pi * p) ** 2           # kutub rendah -> naik -> turun
        lp += a * (rnd.uniform(-1, 1) - lp)
        out[i] = int(32767 * vol * lp * math.sin(math.pi * p) ** 1.5 * 2.2)
    return out


def moves(scenes, i, mode=None):
    """Transisi masuk scene i menggeser layar? (aturan yang sama dengan transitionOf di runtime.js)"""
    sc, pv = scenes[i], scenes[i - 1]
    t = sc.get("transition") or (mode if mode and mode != "auto" else None)
    if t:
        return t in ("wipe", "push")
    return (sc.get("layout") in ("section", "outro") or (sc.get("tone") or "") != (pv.get("tone") or "")
            or bool(sc.get("chapter") and pv.get("chapter") and sc["chapter"] != pv["chapter"]))


def events(scenes, mode=None):
    """-> [(detik, jenis, volume)] berurutan."""
    ev = []
    for i, sc in enumerate(scenes):
        t0 = sc["start"]
        if i > 0 and moves(scenes, i, mode):
            ev.append((t0 - 0.05, "whoosh", 1.0))
        skip = set()
        if sc.get("layout") == "search":
            n, a, d = len(sc["query"]), sc["typeAt"], sc["typeDur"]
            ev += [(t0 + a + d * (k + 1) / n, "key", 0.8 + 0.2 * ((k * 7) % 3) / 2) for k in range(n) if sc["query"][k] != " "]
            ev.append((t0 + sc["filterAt"] + 0.45, "pop", 0.9))
            skip = {round(a, 3), round(sc["filterAt"], 3)}
        if sc.get("layout") == "demo" and sc.get("cursor") is not False:
            for s in sc.get("steps") or []:
                if s.get("w") is not None and s.get("click") is not False and "at" in s:
                    ev.append((t0 + s["at"] + 0.85, "click", 1.0))
        last, k = -9.0, 0
        for at in sorted(set(sc.get("cues", {}).values())):
            if round(at, 3) in skip or at - last < 0.25:
                continue
            # beruntun: dua warna bunyi bergantian dan makin pelan, supaya tidak terdengar seperti mesin
            ev.append((t0 + at + 0.06, "pop" if k % 2 == 0 else "pop2", max(0.55, 1 - 0.12 * k)))
            last, k = at, k + 1
    return sorted(ev)


def build(path, total, scenes, mode=None):
    """scenes: list timeline scene. Tulis WAV mono 48k sepanjang total detik. Return jumlah event."""
    import wave
    n = int(round(total * SR))
    buf = array.array("h", [0] * n)
    bank = {"pop": _tone(0.20, 0.30, 520, 380, 38, 24), "pop2": _tone(0.20, 0.27, 440, 320, 38, 24), "whoosh": _whoosh(),
            "click": _tone(0.05, 0.34, 1500, 900, 160, 110, 0.35, 3), "key": _tone(0.035, 0.15, 900, 500, 220, 150, 0.55, 5)}
    ev = events(scenes, mode)
    for t, kind, vol in ev:
        s, i = bank[kind], int(t * SR)
        if i < 0 or i >= n:
            continue
        for k in range(min(len(s), n - i)):
            v = buf[i + k] + int(s[k] * vol)
            buf[i + k] = 32767 if v > 32767 else -32768 if v < -32768 else v
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(buf.tobytes())
    return len(ev)
