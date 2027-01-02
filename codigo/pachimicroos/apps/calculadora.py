"""Calculadora científica con historial, memoria y conversor de unidades."""
import ast
import math
import operator as op

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QComboBox, QDoubleSpinBox, QGridLayout, QLineEdit, QSizePolicy

from core import bus
from core.paths import data_file
from core.ui import Boton, Fila, H, Pagina, Seg, V, btn, cabeza, card, dim, h2, ib, lab, scroll, vaciar

ARCHIVO = data_file("calculadora.json")
_OPS = {ast.Add: op.add, ast.Sub: op.sub, ast.Mult: op.mul, ast.Div: op.truediv, ast.Mod: op.mod, ast.USub: op.neg, ast.UAdd: op.pos}
UNIDADES = {
    "Longitud": {"m": 1, "km": 1000, "cm": .01, "mm": .001, "mi": 1609.344, "yd": .9144, "ft": .3048, "in": .0254},
    "Masa": {"kg": 1, "g": .001, "mg": 1e-6, "t": 1000, "lb": .45359237, "oz": .028349523125},
    "Volumen": {"L": 1, "mL": .001, "m³": 1000, "gal (EE. UU.)": 3.785411784, "taza": .2365882365, "fl oz": .0295735295625},
    "Datos": {"MB": 1, "B": 1e-6, "KB": .001, "GB": 1000, "TB": 1e6, "KiB": 1.024e-3, "MiB": 1.048576, "GiB": 1073.741824},
    "Tiempo": {"h": 3600, "s": 1, "min": 60, "día": 86400, "semana": 604800, "hora Bistrain": 3000},
    "Velocidad": {"km/h": 1 / 3.6, "m/s": 1, "mph": .44704, "nudo": .514444},
    "Temperatura": {"°C": None, "°F": None, "K": None},
}


def _pot(a, b):
    if abs(b) > 5000 or (abs(a) > 1e6 and abs(b) > 400):
        raise ValueError("Número demasiado grande")
    return a ** b


def evaluar(txt, grados=True, ans=0.0):
    """Evalúa solo aritmética: nunca ejecuta código."""
    t = txt.replace("×", "*").replace("÷", "/").replace("−", "-").replace("^", "**").replace("π", "pi").replace("√", "raiz").replace(",", ".")
    import re
    t = re.sub(r"(\d+(?:\.\d+)?|\))!", r"fact(\1)", t) if "!" in t and ")!" not in t else t
    t = re.sub(r"(\d+(?:\.\d+)?)%(?!\s*[\d(a-z])", r"(\1/100)", t)
    t = re.sub(r"(\d|\))\s*(?=(pi|raiz|sen|cos|tan|ln|log|ans)\b|\()", r"\1*", t)
    t = re.sub(r"\b(raiz)\s*(\d+(?:\.\d+)?)", r"\1(\2)", t)
    for _ in range(t.count("(") - t.count(")")):
        t += ")"
    a = math.radians if grados else (lambda x: x)
    b = math.degrees if grados else (lambda x: x)
    fs = dict(sen=lambda x: math.sin(a(x)), sin=lambda x: math.sin(a(x)), cos=lambda x: math.cos(a(x)), tan=lambda x: math.tan(a(x)),
              asen=lambda x: b(math.asin(x)), acos=lambda x: b(math.acos(x)), atan=lambda x: b(math.atan(x)), raiz=math.sqrt, sqrt=math.sqrt, ln=math.log,
              log=math.log10, abs=abs, exp=math.exp, fact=lambda x: math.factorial(int(x)) if 0 <= x <= 170 and x == int(x) else (_ for _ in ()).throw(ValueError("Factorial fuera de rango")))
    cs = dict(pi=math.pi, e=math.e, ans=ans)

    def v(n):
        if isinstance(n, ast.Expression):
            return v(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return n.value
        if isinstance(n, ast.BinOp):
            if isinstance(n.op, ast.Pow):
                return _pot(v(n.left), v(n.right))
            return _OPS[type(n.op)](v(n.left), v(n.right))
        if isinstance(n, ast.UnaryOp):
            return _OPS[type(n.op)](v(n.operand))
        if isinstance(n, ast.Name):
            return cs[n.id]
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and len(n.args) == 1:
            return fs[n.func.id](v(n.args[0]))
        raise ValueError("No entiendo esa operación")
    return v(ast.parse(t.strip(), mode="eval"))


def bonito(x):
    if isinstance(x, complex):
        raise ValueError("No tiene resultado real")
    if isinstance(x, int) and abs(x) < 10 ** 15:
        return f"{x:,}".replace(",", " ")
    x = float(x)
    if abs(x) < 1e-13:
        x = 0.0
    if x == int(x) and abs(x) < 1e15:
        return f"{int(x):,}".replace(",", " ")
    return f"{x:.12g}"


class CalculadoraWidget(Pagina):
    TECLAS = ["sen(", "cos(", "tan(", "(", ")", "ln(", "log(", "√(", "^", "!", "7", "8", "9", "÷", "C", "4", "5", "6", "×", "⌫", "1", "2", "3", "−", "π", "0", ".", "%", "+", "="]

    def __init__(self):
        super().__init__()
        self.hist, self.ans = bus.leer_json(ARCHIVO, []), 0.0
        if self.hist:
            self.ans = self.hist[0][2]
        self.q = QLineEdit()
        self.q.setAlignment(Qt.AlignRight)
        self.q.setPlaceholderText("0")
        self.q.setStyleSheet("QLineEdit { font-size: 30px; font-weight: 700; min-height: 64px; }")
        self.q.textChanged.connect(self._previo)
        self.q.returnPressed.connect(self.calcular)
        self.prev = lab(" ", "ac", z=5)
        self.prev.setAlignment(Qt.AlignRight)
        self.ang = Seg(["Grados", "Radianes"], lambda _: self._previo())
        g = QGridLayout()
        g.setSpacing(8)
        for i, t in enumerate(self.TECLAS):
            b = Boton(t, kind="pri" if t == "=" else "warm" if t == "C" else "sec", cb=lambda t=t: self.tecla(t))
            b.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
            b.setStyleSheet("QPushButton { font-size: 18px; }")
            b.setFocusPolicy(Qt.NoFocus)
            g.addWidget(b, i // 5, i % 5)
        izq = V(self.q, self.prev, H(self.ang, None, btn("Copiar resultado", "copiar", lambda: QGuiApplication.clipboard().setText(bonito(self.ans)))), (g, 1), g=10)
        self.lista = V(g=0)
        # conversor
        self.cat, self.ua, self.ub = QComboBox(), QComboBox(), QComboBox()
        self.cat.addItems(UNIDADES)
        self.va = QDoubleSpinBox()
        self.va.setRange(-1e12, 1e12)
        self.va.setDecimals(4)
        self.va.setValue(1)
        self.vb = lab("", "grande")
        self.cat.currentTextChanged.connect(self._unidades)
        for s in (self.ua.currentTextChanged, self.ub.currentTextChanged, self.va.valueChanged):
            s.connect(self._convertir)
        conv = card(H(h2("Convertir unidades"), None, self.cat), H((self.va, 1), (self.ua, 1)), H(ib("rep", "Intercambiar", self._girar), (self.ub, 1)), self.vb, g=9)
        der = V(conv, card(H(h2("Historial"), None, ib("basura", "Borrar historial", self._limpiar, d=30, z=15)), self.lista), None, g=12)
        s = scroll(der)
        s.setFixedWidth(340)
        self.setLayout(V(cabeza("calculadora"), (H((izq, 1), s, g=18), 1), g=10, m=(20, 8, 20, 16)))
        self._unidades(self.cat.currentText())
        self._pinta()
        self.decir("Escribe con el teclado: 2+3*4, sen(30), √16, 15% … Intro calcula")

    def showEvent(self, e):
        super().showEvent(e)
        self.q.setFocus()

    def tecla(self, t):
        if t == "C":
            self.q.clear()
        elif t == "⌫":
            self.q.backspace()
        elif t == "=":
            self.calcular()
        else:
            self.q.insert(t)
        self.q.setFocus()

    def _previo(self, *_):
        try:
            self.prev.setText("= " + bonito(evaluar(self.q.text(), self.ang.i == 0, self.ans)) if self.q.text().strip() else " ")
        except Exception:
            self.prev.setText(" ")

    def calcular(self):
        t = self.q.text().strip()
        if not t:
            return
        try:
            r = evaluar(t, self.ang.i == 0, self.ans)
            s = bonito(r)
        except ZeroDivisionError:
            return self.decir("No se puede dividir entre cero")
        except ValueError as e:
            return self.decir(str(e) if " " in str(e) and "math" not in str(e) else "Esa operación no tiene resultado")
        except Exception:
            return self.decir("No entiendo esa operación. Revisa los paréntesis.")
        self.ans = r
        self.hist = [[t, s, r]] + [h for h in self.hist if h[0] != t][:99]
        bus.guardar_json(ARCHIVO, self.hist)
        self.q.setText(s.replace(" ", ""))
        self.decir(f"{t} = {s}")
        self._pinta()

    def _pinta(self):
        vaciar(self.lista)
        for t, s, r in self.hist[:30]:
            f = Fila((V(dim(t, corta=True), lab(s, "b", corta=True), g=1), 1), ib("copiar", "Copiar", lambda s=s: QGuiApplication.clipboard().setText(s.replace(" ", "")), d=30, z=14), linea=True)
            f.clic.connect(lambda t=t: self.q.setText(t))
            self.lista.addWidget(f)
        if not self.hist:
            self.lista.addWidget(dim("Haz clic en un cálculo para reusarlo.", wrap=True))

    def _limpiar(self):
        self.hist = []
        bus.guardar_json(ARCHIVO, [])
        self._pinta()

    def _unidades(self, c):
        for x, i in ((self.ua, 0), (self.ub, 1)):
            x.blockSignals(True)
            x.clear()
            x.addItems(UNIDADES[c])
            x.setCurrentIndex(i)
            x.blockSignals(False)
        self._convertir()

    def _girar(self):
        a, b = self.ua.currentIndex(), self.ub.currentIndex()
        self.ua.setCurrentIndex(b)
        self.ub.setCurrentIndex(a)

    def _convertir(self, *_):
        c, a, b, v = self.cat.currentText(), self.ua.currentText(), self.ub.currentText(), self.va.value()
        if not a or not b:
            return
        if c == "Temperatura":
            k = {"°C": v + 273.15, "°F": (v - 32) / 1.8 + 273.15, "K": v}[a]
            r = {"°C": k - 273.15, "°F": (k - 273.15) * 1.8 + 32, "K": k}[b]
        else:
            r = v * UNIDADES[c][a] / UNIDADES[c][b]
        self.vb.setText(f"{r:.6g} {b}")
