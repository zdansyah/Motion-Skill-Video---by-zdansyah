"""Efek suara minimalis (pure Python, tanpa dependensi): 'pop' saat elemen muncul, 'whoosh' saat pergantian scene.
Ditaruh PERSIS di waktu visualnya (timeline.json), jadi tidak mungkin meleset dari animasi."""
import array
import math
import random

SR = 48000


def _pop(vol=0.30):
    n = int(0.20 * SR)
    out, ph = array.array("h", [0] * n), 0.0
    for i in range(n):
        t = i / SR
        ph += 2 * math.pi * (520 + 380 * math.exp(-t * 38)) / SR
        out[i] = int(32767 * vol * math.sin(ph) * math.exp(-t * 24) * min(1.0, i / 90))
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


def build(path, total, scenes, cue_lead=0.12):
    """scenes: list timeline scene. Tulis WAV mono 48k sepanjang total detik. Return jumlah event."""
    import wave
    n = int(round(total * SR))
    buf = array.array("h", [0] * n)
    pop, whoosh = _pop(), _whoosh()

    def put(sample, t):
        i = int(t * SR)
        if i < 0 or i >= n:
            return
        for k in range(min(len(sample), n - i)):
            v = buf[i + k] + sample[k]
            buf[i + k] = 32767 if v > 32767 else -32768 if v < -32768 else v

    ev = 0
    for idx, sc in enumerate(scenes):
        if idx > 0:
            tr = sc.get("transition") or {"type": "fade", "dur": 0.1}
            if tr["type"] != "none":
                put(whoosh, sc["start"] - tr["dur"] / 2)
                ev += 1
        last = -9.0
        for at in sorted(set(sc.get("cues", {}).values())):
            t = sc["start"] + at + cue_lead * 0.5
            if t - last >= 0.25:
                put(pop, t)
                last = t
                ev += 1
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(buf.tobytes())
    return ev
