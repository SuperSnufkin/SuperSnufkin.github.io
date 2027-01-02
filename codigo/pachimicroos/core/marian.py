"""Corre los modelos de traducción de Mozilla (Firefox Translations) solo con NumPy: codificador Transformer y decodificador SSRU."""
import struct

import numpy as np
import sentencepiece


def _lee(ruta):
    b = np.memmap(ruta, np.uint8, "r")
    u = lambda f, o: struct.unpack_from(f, b, o)
    v, n = u("<QQ", 0)
    if v != 1 or n > 5000:
        raise ValueError("no es un modelo que se conozca")
    o, cab = 16, []
    for k in range(n):
        cab.append(u("<4Q", o))
        o += 32
    nombres = []
    for h in cab:
        nombres.append(bytes(b[o:o + h[0] - 1]).decode())
        o += h[0]
    formas = []
    for h in cab:
        formas.append(u(f"<{h[2]}i", o))
        o += 4 * h[2]
    o += 8 + u("<Q", o)[0]
    w, conf = {}, ""
    for h, nom, s in zip(cab, nombres, formas):
        d, k = b[o:o + h[3]], int(np.prod(s))
        o += h[3]
        if nom.startswith("special:"):
            conf = bytes(d).decode("utf-8", "replace")
        elif "QuantMultA" in nom:
            continue
        elif h[1] == 0x404:
            w[nom] = np.frombuffer(d[:4 * k], "<f4").reshape(s).copy()
        else:  # 8 bits y, detrás, por cuánto se multiplicaron
            a = np.frombuffer(d[:k], np.int8)
            a = a.reshape(s) if "Wemb" in nom else a.reshape(s[::-1]).T  # las matrices de las capas van volteadas
            w[nom] = np.ascontiguousarray(a, np.float32) / np.frombuffer(d[k:k + 4], "<f4")[0]
    return w, dict(l.split(": ", 1) for l in conf.splitlines() if ": " in l)


def _suave(x):
    x -= x.max(-1, keepdims=True)
    np.exp(x, x)
    x /= x.sum(-1, keepdims=True)
    return x


class Modelo:
    def __init__(self, ruta, vocab, vocab_dest=None):
        self.w, c = _lee(ruta)
        self.sp = sentencepiece.SentencePieceProcessor(model_file=vocab)
        self.sd = sentencepiece.SentencePieceProcessor(model_file=vocab_dest) if vocab_dest else self.sp
        self.cab, self.enc, self.dec = int(c["transformer-heads"]), int(c["enc-depth"]), int(c["dec-depth"])
        if c.get("dec-cell") != "ssru" or c.get("transformer-decoder-autoreg") != "rnn":
            raise ValueError("arquitectura desconocida")
        w = self.w
        self.e1 = w.get("Wemb", w.get("encoder_Wemb"))
        self.e2 = w.get("Wemb", w.get("decoder_Wemb"))
        self.sal = w.get("decoder_ff_logit_out_W", None)
        self.sal = self.e2 if self.sal is None else self.sal.T if self.sal.shape[0] == self.e2.shape[1] else self.sal
        self.dim = self.e1.shape[1]
        n = self.dim // 2
        f = np.exp(np.arange(n) * -np.log(10000) / (n - 1))[None] * np.arange(1024)[:, None]
        self.pos = np.concatenate([np.sin(f), np.cos(f)], 1).astype(np.float32)

    def _norma(self, x, p):
        x = x - x.mean(-1, keepdims=True)
        x /= np.sqrt((x * x).mean(-1, keepdims=True) + 1e-9)
        return x * self.w[p + "_ln_scale"] + self.w[p + "_ln_bias"]

    def _parte(self, x, p, l):
        x = x @ self.w[f"{p}_W{l}"] + self.w[f"{p}_b{l}"]
        return x.reshape(*x.shape[:2], self.cab, -1).transpose(0, 2, 1, 3)

    def _atiende(self, q, k, v, m, p):
        a = self._parte(q, p, "q") @ k.transpose(0, 1, 3, 2) / np.sqrt(self.dim // self.cab).astype(np.float32)
        o = (_suave(a + m) @ v).transpose(0, 2, 1, 3).reshape(q.shape)
        return self._norma(o @ self.w[p + "_Wo"] + self.w[p + "_bo"] + q, p + "_Wo")

    def _densa(self, x, p):
        h = x @ self.w[p + "_W1"] + self.w[p + "_b1"]
        np.maximum(h, 0, h)
        return self._norma(h @ self.w[p + "_W2"] + self.w[p + "_b2"] + x, p + "_ffn")

    def lote(self, fs):
        """Traduce a la vez varias frases ya partidas en piezas (con su fin). Devuelve las piezas de salida."""
        w, raiz = self.w, np.sqrt(self.dim).astype(np.float32)
        n, L = len(fs), max(map(len, fs))
        ids, m = np.zeros((n, L), np.int64), np.full((n, 1, 1, L), -1e9, np.float32)
        for i, f in enumerate(fs):
            ids[i, :len(f)] = f
            m[i, 0, 0, :len(f)] = 0
        x = self.e1[ids] * raiz + self.pos[:L]
        for l in range(1, self.enc + 1):
            p = f"encoder_l{l}_self"
            x = self._densa(self._atiende(x, self._parte(x, p, "k"), self._parte(x, p, "v"), m, p), f"encoder_l{l}_ffn")
        kv = [(self._parte(x, f"decoder_l{l}_context", "k"), self._parte(x, f"decoder_l{l}_context", "v")) for l in range(1, self.dec + 1)]
        c = [np.zeros((n, 1, self.dim), np.float32) for _ in range(self.dec)]
        y, sal, vivas = np.zeros((n, 1, self.dim), np.float32), [[] for _ in fs], np.arange(n)
        for t in range(min(1000, 3 * L + 24)):
            x = y * raiz + self.pos[t]
            for l in range(self.dec):
                p = f"decoder_l{l + 1}"
                f = 1 / (1 + np.exp(-(x @ w[p + "_rnn_Wf"] + w[p + "_rnn_bf"])))
                c[l] = f * c[l] + (1 - f) * (x @ w[p + "_rnn_W"])
                x = self._norma(np.maximum(c[l], 0) + x, p + "_rnn_ffn")
                x = self._densa(self._atiende(x, *kv[l], m, p + "_context"), p + "_ffn")
            z = x[:, 0] @ self.sal.T + w["decoder_ff_logit_out_b"]
            z[:, 1] = -1e9  # nunca «desconocido»
            s = z.argmax(-1)
            for i, k in zip(vivas, s):
                if k:
                    sal[i].append(int(k))
            q = s != 0
            if not q.any():
                break
            if not q.all():  # las que terminaron dejan de gastar
                vivas, s, m, x = vivas[q], s[q], m[q], x[q]
                c, kv = [a[q] for a in c], [(a[q], b[q]) for a, b in kv]
            y = self.e2[s][:, None]
        return sal

    def frases(self, l, avance=None):
        ps = [self.sp.encode(t)[:500] + [0] for t in l]
        o, r, k = sorted(range(len(l)), key=lambda i: len(ps[i])), [""] * len(l), 0
        while k < len(o):
            j = k + 1
            while j < len(o) and (j - k + 1) * len(ps[o[j]]) <= 1400 and j - k < 48:
                j += 1
            for i, s in zip(o[k:j], self.lote([ps[i] for i in o[k:j]])):
                r[i] = self.sd.decode(s)
            k = j
            if avance:
                avance(k / len(o))
        return r
