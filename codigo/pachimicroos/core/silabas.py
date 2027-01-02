"""Sílabas métricas en español, con sinalefa: «Niebla en el monte» suma cinco."""
import re

_F, _D, _DT = "aeoáéó", "iuü", "íú"
_V = _F + _D + _DT


def palabra(p):
    p = re.sub(r"[^a-záéíóúüñ]", "", p.lower())
    if not p:
        return 0
    if p == "y":
        return 1
    p = re.sub(r"qu(?=[eiéí])", "q", p)
    p = re.sub(r"gu(?=[eiéí])", "g", p)
    p = re.sub(r"y$", "i", p)
    n = 0
    for g in re.findall(f"[{_V}]+", p):
        n += 1
        for a, b in zip(g, g[1:]):
            if (a in _F and b in _F) or (a in _DT and b in _F) or (a in _F and b in _DT):
                n += 1
    return max(n, 1)


def linea(t, sinalefa=True):
    ps = [re.sub(r"[^a-záéíóúüñ]", "", w) for w in t.lower().split()]
    ps = [p for p in ps if p]
    n = sum(palabra(p) for p in ps)
    if sinalefa:
        for a, b in zip(ps, ps[1:]):
            if a[-1] in _V + "y" and (re.match(f"h?[{_V}]", b) and not re.match("h[iu]e", b) or b == "y"):
                n -= 1
    return n
