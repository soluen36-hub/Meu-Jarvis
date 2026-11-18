# Substituto minimo do Qt para testar a LOGICA (nao o desenho) sem PySide6.
import sys, types, colorsys


class _Meta(type):
    def __getattr__(cls, n):
        if n.startswith("__"):
            raise AttributeError(n)
        return _D()


class _D(metaclass=_Meta):
    def __init__(self, *a, **k): pass
    def __getattr__(self, n):
        if n.startswith("__"):
            raise AttributeError(n)
        return _D()
    def __call__(self, *a, **k): return _D()
    def __truediv__(self, o): return 0.0


class FakeQColor:
    """Implementa so o que o codigo usa, com a mesma semantica do QColor (HSV: h 0-359, s/v 0-255)."""
    def __init__(self, a=0, g=None, b=None, al=255):
        if isinstance(a, FakeQColor):
            self._r, self._g, self._b, self._a = a._r, a._g, a._b, a._a
            self._ok = a.isValid()          # o QColor real preserva a invalidez ao copiar
            return
        elif isinstance(a, str):
            s = a.lstrip("#")
            if len(s) == 6 and all(ch in "0123456789abcdefABCDEF" for ch in s):
                self._r, self._g, self._b, self._a = int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16), 255
                self._ok = True
            else:
                self._r = self._g = self._b = 0; self._a = 255; self._ok = False
                return
        else:
            self._r, self._g, self._b, self._a = int(a), int(g), int(b), int(al)
        self._ok = True

    def isValid(self): return getattr(self, "_ok", True)
    def red(self): return self._r
    def green(self): return self._g
    def blue(self): return self._b
    def alpha(self): return self._a
    def setAlpha(self, v): self._a = int(v)
    def rgb(self): return (0xFF << 24) | (self._r << 16) | (self._g << 8) | self._b
    def name(self): return "#%02x%02x%02x" % (self._r, self._g, self._b)

    def _hsv(self):
        h, s, v = colorsys.rgb_to_hsv(self._r / 255, self._g / 255, self._b / 255)
        return h, s, v
    def hue(self):
        h, s, v = self._hsv()
        return -1 if s == 0 else int(round(h * 360)) % 360
    def saturation(self): return int(round(self._hsv()[1] * 255))
    def value(self): return int(round(self._hsv()[2] * 255))

    @staticmethod
    def fromHsv(h, s, v, a=255):
        r, g, b = colorsys.hsv_to_rgb((h % 360) / 360, s / 255, v / 255)
        return FakeQColor(int(round(r * 255)), int(round(g * 255)), int(round(b * 255)), a)


class _Sinal:
    def __init__(self): self.ligados = []
    def connect(self, f): self.ligados.append(f)
    def emit(self, *a):
        for f in list(self.ligados): f(*a)
    def disconnect(self, *a): self.ligados = []


class _Estado(_D):
    """Widget com estado (habilitado, visivel, marcado, texto) para testar regras da interface."""
    def __init__(self, *a, **k):
        self._en, self._vis, self._chk, self._txt = True, True, False, a[0] if a and isinstance(a[0], str) else ""
        self._checkable = False
        self.clicked = _Sinal(); self.toggled = _Sinal(); self.returnPressed = _Sinal(); self.textChanged = _Sinal()
        self.currentIndexChanged = _Sinal()
        self._filhos = []
        self._ph = ""
    def setEnabled(self, v): self._en = bool(v)
    def isEnabled(self): return self._en
    def setVisible(self, v): self._vis = bool(v)
    def isVisible(self): return self._vis
    def setCheckable(self, v): self._checkable = bool(v)
    def setChecked(self, v): self._chk = bool(v)
    def isChecked(self): return self._chk
    def setText(self, t): self._txt = t
    def text(self): return self._txt
    def clear(self): self._txt = ""
    def setPlaceholderText(self, t): self._ph = t
    def blockSignals(self, v): return False
    def addWidget(self, w, *a, **k): self._filhos.append(w)
    def count(self): return 0
    def addButton(self, b, *a): pass
    def setParent(self, p): pass


class _Combo(_Estado):
    def __init__(self, *a, **k):
        super().__init__(*a, **k); self._itens = []; self._i = 0
    def addItem(self, t, d=None): self._itens.append((t, d))
    def findData(self, d):
        for i, (_, x) in enumerate(self._itens):
            if x == d: return i
        return -1
    def setCurrentIndex(self, i): self._i = i
    def currentIndex(self): return self._i
    def currentData(self): return self._itens[self._i][1] if self._itens else None


class _Pilha(_Estado):
    def __init__(self, *a, **k):
        super().__init__(*a, **k); self._ws = []; self._atual = None
    def addWidget(self, w, *a, **k):
        self._ws.append(w)
        if self._atual is None: self._atual = w
    def setCurrentWidget(self, w): self._atual = w
    def currentWidget(self): return self._atual


def instalar():
    for n in ("PySide6", "PySide6.QtCore", "PySide6.QtGui", "PySide6.QtWidgets", "PySide6.QtNetwork"):
        m = types.ModuleType(n)
        m.__getattr__ = lambda x: _Meta(x, (_D,), {})
        sys.modules[n] = m
    sys.modules["PySide6.QtCore"].Signal = lambda *a, **k: _D()
    sys.modules["PySide6.QtCore"].Qt = _D()
    sys.modules["PySide6.QtGui"].QColor = FakeQColor
    W = sys.modules["PySide6.QtWidgets"]
    for nome in ("QPushButton", "QCheckBox", "QLineEdit", "QProgressBar", "QLabel", "QWidget"):
        setattr(W, nome, type(nome, (_Estado,), {}))
    W.QComboBox = _Combo
    W.QStackedWidget = _Pilha
    return _D
