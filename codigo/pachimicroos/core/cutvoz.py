"""PachiCut: subtítulos automáticos en tu equipo. Detecta la voz, la transcribe con Whisper y la traduce al inglés.

Uso: python cutvoz.py trabajo.json  (p: proyecto, lengua, traduce, largo)"""
import json
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np

from core import cutmodelovoz
from core.cutmodelo import Escena, nid

INVENTOS = ("amara.org", "subtítulos realizados", "subtitulado por", "suscríbete al canal", "suscribete al canal", "gracias por ver el video", "thanks for watching", "subtitles by", "www.", "¡gracias por ver")


def limpia(s):
    """Whisper inventa frases en los silencios y a veces repite."""
    s = re.sub(r"[\[(][^\])]{0,40}[\])]", "", re.sub(r"\s+", " ", s.strip())).replace("♪", "").strip()
    if len(s) < 90 and any(x in s.lower() for x in INVENTOS):
        return ""
    w, r, i = s.split(" "), [], 0
    while i < len(w):
        r.append(w[i])
        for n in range(1, 7):
            if len(r) >= n:
                u, k, v = r[-n:], i + 1, 0
                while w[k:k + n] == u:
                    k, v = k + n, v + 1
                if v >= 2:
                    i = k - 1
                    break
        i += 1
    s = " ".join(r)
    return s if any(c.isalnum() for c in s) else ""


def trozos(s, mx):
    """Corta en partes de hasta mx letras: primero por frases y luego parejo; una coma cercana gana."""
    fr, a, r = [], "", []
    for x in s.split():
        a = f"{a} {x}".strip()
        if x[-1] in ".?!…" and len(a) > 3:
            fr.append(a)
            a = ""
    for f in fr + ([a] if a else []):
        if r and (len(f) < 14 or len(r[-1]) < 14) and len(r[-1]) + len(f) < mx:
            r[-1] += " " + f
            continue
        if len(f) <= mx:
            r.append(f)
            continue
        n, w, b, hechas, usado = math.ceil(len(f) / mx), f.split(" "), "", 0, 0
        for i, x in enumerate(w):
            c, meta = f"{b} {x}".strip(), (len(f) - usado) / max(1, n - hechas)
            coma = b and b[-1] in ",;:" and len(b) > meta * .6
            if b and (len(c) > mx or (hechas < n - 1 and (coma or len(c) - meta > meta - len(b)))):
                r.append(b)
                usado, hechas, b = usado + len(b) + 1, hechas + 1, x
            else:
                b = c
        if len(b) < 11 and r and len(r[-1]) + len(b) < mx * 1.4:
            r[-1] += " " + b
        else:
            r.append(b)
    return r


def reparte(s, pesos):
    """Reparte una traducción en partes parecidas a los pesos dados."""
    w, n = s.split(), len(pesos)
    tot, pt, r, i, ac, meta = sum(len(x) + 1 for x in w), sum(pesos), [], 0, 0, 0
    for k in range(n):
        meta += pesos[k] / pt * tot
        b = []
        while i < len(w) and (k == n - 1 or not b or (ac + (len(w[i]) + 1) / 2 <= meta and len(w) - i > n - 1 - k)):
            b.append(w[i])
            ac += len(w[i]) + 1
            i += 1
        r.append(" ".join(b))
    return r


def traduccion(en, ls):
    """La traducción de cada línea. Si hay las mismas frases que en el original, van una a una."""
    gr, g = [], []
    for x in ls:
        g.append(len(x))
        if x[-1] in ".?!…":
            gr.append(g)
            g = []
    gr += [g] if g else []
    fr = re.findall(r"[^.?!…]+[.?!…]*", en)
    if len(fr) != len(gr):
        return reparte(en, [len(x) for x in ls])
    return [y for f, p in zip(fr, gr) for y in reparte(f, p)]


def tiempos(tr, ini, a):
    """Tiempos por número de letras, ajustados a la pausa más cercana. a es mono a 16 kHz desde ini (ms)."""
    n = len(a) // 320
    e = np.zeros(n + 1)
    e[:n] = (a[:n * 320].reshape(n, 320) ** 2).sum(1)
    tot, ac, p, r = sum(len(x) + 2 for x in tr), 0, 0, []
    for k, x in enumerate(tr):
        ac += len(x) + 2
        q = round(ac / tot * n)
        if k < len(tr) - 1:
            z = np.arange(max(p + 15, q - 25), min(n - 3, q + 25) + 1)
            if len(z):
                q = int(z[np.argmin(e[z - 1] + e[z] + e[z + 1] + np.abs(z - q) * .002)])
        else:
            q = n
        r.append((ini + p * 20, ini + q * 20, x))
        p = q
    return r


def corre(job, avance):
    import sherpa_onnx as so

    from core.cutmotor import Mezclador, pcm_listo, prepara_sonido
    d = cutmodelovoz.ruta
    if cutmodelovoz.falta():
        avance("Bajando el reconocimiento de voz, solo esta vez", 0)
        try:
            cutmodelovoz.baja(lambda p: avance("Bajando el reconocimiento de voz, solo esta vez", p))
        except Exception as x:
            raise RuntimeError(f"no se pudo bajar el reconocimiento de voz ({x}). Revisa tu conexión; seguirá donde se quedó") from x
    p = Escena(job["p"])
    avance("Escuchando el sonido", 0)
    prepara_sonido(p)
    mz, tot = Mezclador(p, pcm_listo, True), p.dur * 48 // 1000
    c = so.VadModelConfig()
    s = c.silero_vad
    s.model, s.min_silence_duration, s.min_speech_duration, s.max_speech_duration, s.window_size, s.threshold = d("vad.onnx"), .3, .2, 14, 512, .45
    c.sample_rate, c.num_threads = 16000, 1
    vad, ts, q = so.VoiceActivityDetector(c, 60), [], 0

    def saca():
        while not vad.empty():
            ts.append([vad.front.start / 16, np.array(vad.front.samples, np.float32)])
            vad.pop()
    k = np.sinc(np.arange(-24, 25) / 3) * np.hanning(51)[1:-1]  # de 48 a 16 kHz
    k /= k.sum()
    cola = np.zeros(48, np.float32)
    while q < tot:
        x = np.concatenate([cola, mz.mezcla(q, 15360).mean(1)])
        cola = x[-48:]
        y = np.convolve(x, k, "valid")[::3].astype(np.float32)
        for i in range(0, len(y), 512):
            vad.accept_waveform(y[i:i + 512])
            saca()
        q += 15360
        avance("Buscando la voz", .08 * min(1, q / tot))
    vad.flush()
    saca()
    if not ts:
        return []
    len_, tr = job["lengua"], job["traduce"] and job["lengua"] != "en"
    pasos, largo = (2 if tr else 1), sum(len(t[1]) for t in ts)
    for n in range(pasos):
        avance("Cargando la traducción" if n else "Cargando el reconocimiento", .08 + .92 * n / pasos)
        r = so.OfflineRecognizer.from_whisper(d("encoder.onnx"), d("decoder.onnx"), d("tokens.txt"), language=len_, task="translate" if n else "transcribe", num_threads=max(2, min(8, (os.cpu_count() or 4) * 3 // 4)), tail_paddings=1000)
        h = 0
        for t in ts:
            z = r.create_stream()
            z.accept_waveform(16000, t[1])
            r.decode_stream(z)
            t.append(limpia(z.result.text))
            h += len(t[1])
            avance("Traduciendo al inglés" if n else "Transcribiendo", .08 + .92 * (n + h / largo) / pasos)
        del r
    o = []
    for t in ts:
        if t[2]:
            l = tiempos(trozos(t[2], job["largo"]), t[0], t[1])
            en = traduccion(t[3], [x[2] for x in l]) if tr and t[3] else [x[2] if len_ == "en" else "" for x in l]
            o += [dict(id=nid(), start=round(a), end=round(min(p.dur / 1000, b + 120)), text=x, en=e) for (a, b, x), e in zip(l, en)]
    for a, b in zip(o, o[1:]):  # que no se encimen
        a["end"] = min(a["end"], b["start"])
    return [x for x in o if x["end"] > x["start"] + 40]


if __name__ == "__main__":
    def dice(**k):
        print(json.dumps(k), flush=True)
    try:
        with open(sys.argv[1]) as f:
            dice(ev="subsfin", items=corre(json.load(f), lambda t, p: dice(ev="subs", t=t, p=p)))
    except Exception as x:
        dice(ev="subsfin", error=f"No se pudo transcribir: {x}")
    sys.stdout.flush()
    os._exit(0)
