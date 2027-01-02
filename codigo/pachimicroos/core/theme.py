"""Temas de PachiMicroOS 4: colores, tipografía y hoja de estilos global.

Cada tema es un juego de colores con nombre. Los widgets usan propiedades
(kind, role) y todos siguen el tema activo sin llevar colores propios.
"""
from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QColor, QFont, QFontDatabase, QPalette
from PySide6.QtWidgets import QApplication

from core.paths import data_dir, resource

_K = "bg pan up up2 line hair ac on ink dim alt warm onw danger".split()


def _t(name, a, b, colores):
    d = dict(zip(_K, colores.split()))
    d.update(name=name, a=a, b=b)
    return d


THEMES = {
    "hacker": _t("Hacker", "#000000", "#00ff00",
              "#040a06 #08130c #10241a #1d3d2b #2b6a42 #1f4630 #3dff7a #03140a #e4f7ea #86c49c #4fdcf0 #ffb238 #241500 #ff6b6b"),
    "ambar": _t("Ámbar", "#000000", "#ffbf00",
              "#0a0700 #151002 #261c07 #45340c #7a5c12 #4d3a0a #ffbf00 #1a1200 #fff3d4 #d9a945 #ffe08a #7fe3ff #00202b #ff7a5c"),
    "dos": _t("DOS", "#000080", "#ffffff",
              "#000066 #000080 #0000a8 #3a3ad0 #5555ff #3d3dd8 #ffff55 #000080 #ffffff #c4c4ff #55ffff #55ffff #000055 #ff8a8a"),
    "red": _t("Red", "#c10f0f", "#800002",
              "#6a0002 #800002 #a01416 #c94a4a #e86a6a #b03a3a #ffffff #800001 #ffffff #ffd6d6 #ffe08a #ffe08a #3a0000 #ffb3a0"),
    "candy": _t("Candy", "#e9657c", "#8f1871",
              "#74105a #8f1871 #ad3389 #cf66ab #f39ab0 #b84b95 #ffffff #6d0647 #ffffff #ffe0ea #ffd1f0 #ffd98a #4a0030 #ffb0a0"),
    "gold": _t("Gold", "#bc7410", "#8f4318",
              "#6d2f0c #833b13 #a2521f #c47a3f #e3a75a #aa6530 #ffffff #6d2c06 #ffffff #ffe9c9 #fff1a8 #fff1a8 #4a1500 #ffb9a0"),
    "lime": _t("Lime", "#25bc10", "#228f18",
              "#0a4204 #0f5507 #1c730f #3f9a31 #5fd64a #2c8420 #ffffff #126d06 #ffffff #dcffd2 #eaff9e #eaff9e #173d00 #ffc0a8"),
    "cyan": _t("Cyan", "#1e90ff", "#ffffff",
              "#08437f #0b57a8 #1a6cc2 #4b94dd #7cc0ff #3b86cf #ffffff #0b4f99 #ffffff #ddeeff #ffe680 #ffe680 #3a2a00 #ffc0b0"),
}
ORDER = list(THEMES)


class _Manager(QObject):
    changed = Signal(str)


manager = _Manager()
_current = "hacker"
_font_size = 13
_family = "monospace"


def current() -> dict:
    return THEMES[_current]


def name() -> str:
    return _current


def family() -> str:
    return _family


def font_size() -> int:
    return _font_size


def color(token: str) -> QColor:
    """Color del tema activo, para lo que se pinta a mano (ondas, reglas, gráficas)."""
    return QColor(THEMES[_current][token])


def load_fonts() -> str:
    """Carga las fuentes incluidas y elige la monoespaciada de la interfaz."""
    global _family
    d = resource("assets", "fonts")
    if d.is_dir():
        for f in sorted(d.glob("*.[ot]tf")):
            QFontDatabase.addApplicationFont(str(f))
    disponibles = set(QFontDatabase.families())
    for c in ("JetBrains Mono", "Cascadia Mono", "DejaVu Sans Mono", "Liberation Mono", "Noto Sans Mono"):
        if c in disponibles:
            _family = c
            break
    else:
        _family = QFontDatabase.systemFont(QFontDatabase.FixedFont).family()
    return _family


def _img(nombre, trazo, color_, lado, grosor=2.4) -> str:
    """Pequeñas imágenes que la hoja de estilos necesita como archivo."""
    from core import icons
    f = data_dir() / "cache" / f"{nombre}_{color_[1:]}_{lado}.png"
    if not f.exists():
        f.parent.mkdir(exist_ok=True)
        icons.pixmap(trazo, color_, lado, grosor).save(str(f))
    return f.as_posix()


def build_qss(t: dict, fs: int) -> str:
    x, down = _img("x", "x", t["dim"], 14), _img("abajo", "abajo", t["dim"], 14)
    ok, up_ = _img("ok", "ok", t["on"], 14, 3), _img("arriba", "arriba", t["dim"], 14)
    return f"""
QWidget {{ background: transparent; color: {t['ink']}; font-size: {fs}px; }}
QMainWindow, QDialog, QWidget[fondo="bg"] {{ background-color: {t['bg']}; }}
QWidget[fondo="pan"] {{ background-color: {t['pan']}; }}
QWidget[fondo="up"] {{ background-color: {t['up']}; }}
QFrame[role="card"] {{ background-color: {t['pan']}; border: 0; border-radius: 12px; }}
QFrame[role="caja"] {{ background-color: {t['up']}; border: 0; border-radius: 9px; }}
QFrame[role="seg"] {{ background-color: {t['up']}; border: 0; border-radius: 9px; }}
QFrame[role="linea"] {{ background-color: {t['hair']}; border: 0; }}
QFrame[role="sel"] {{ background-color: {t['up']}; border: 1px solid {t['ac']}; border-radius: 10px; }}
QLabel[role="title"] {{ font-size: {fs + 7}px; font-weight: 700; }}
QLabel[role="grande"] {{ font-size: {fs + 5}px; font-weight: 800; }}
QLabel[role="b"] {{ font-weight: 700; }}
QLabel[role="h2"] {{ font-size: {fs - 1}px; font-weight: 700; color: {t['dim']}; }}
QLabel[role="dim"] {{ color: {t['dim']}; font-size: {fs - 1}px; }}
QLabel[role="ac"] {{ color: {t['ac']}; }}
QLabel[role="alt"] {{ color: {t['alt']}; }}
QLabel[role="warm"] {{ color: {t['warm']}; }}
QPushButton {{ background-color: {t['up']}; color: {t['ink']}; border: 1px solid transparent; border-radius: 8px;
    padding: 0 13px; min-height: 34px; }}
QPushButton:hover {{ background-color: {t['up2']}; }}
QPushButton:focus {{ border-color: {t['warm']}; }}
QPushButton:disabled {{ color: {t['dim']}; background-color: {t['pan']}; }}
QPushButton:checked {{ border-color: {t['ac']}; color: {t['ac']}; }}
QPushButton[kind="pri"] {{ background-color: {t['ac']}; color: {t['on']}; font-weight: 700; }}
QPushButton[kind="pri"]:hover {{ background-color: {t['ink']}; }}
QPushButton[kind="pri"]:disabled {{ background-color: {t['up2']}; color: {t['dim']}; }}
QPushButton[kind="warm"] {{ background-color: {t['warm']}; color: {t['onw']}; font-weight: 700; }}
QPushButton[kind="rec"] {{ background-color: #ff5c5c; color: #1d0303; font-weight: 700; }}
{"".join(f'QPushButton[mini="{d}"] {{ padding: 0; min-height: {d - 2}px; max-height: {d - 2}px; min-width: {d - 2}px; max-width: {d - 2}px; }}' for d in range(20, 61, 1))}
QPushButton[kind="ghost"] {{ background-color: transparent; }}
QPushButton[kind="ghost"]:hover {{ background-color: {t['up']}; }}
QPushButton[kind="peligro"] {{ background-color: transparent; color: {t['danger']}; }}
QPushButton[kind="peligro"]:hover {{ background-color: {t['up']}; }}
QPushButton[kind="seg"] {{ background-color: transparent; color: {t['dim']}; min-height: 30px; padding: 0 11px; border-radius: 7px; }}
QPushButton[kind="seg"]:hover {{ color: {t['ink']}; }}
QPushButton[kind="seg"]:checked {{ background-color: {t['ac']}; color: {t['on']}; font-weight: 700; border-color: transparent; }}
QPushButton[kind="nav"] {{ background-color: transparent; text-align: left; padding: 0 10px; min-height: 24px; }}
QPushButton[kind="nav"]:hover {{ background-color: {t['up']}; }}
QPushButton[kind="nav"][active="true"] {{ background-color: {t['ac']}; color: {t['on']}; font-weight: 700; }}
QPushButton[kind="lado"] {{ background-color: transparent; text-align: left; padding: 0 10px; min-height: 31px; }}
QPushButton[kind="lado"]:hover {{ background-color: {t['up']}; }}
QPushButton[kind="lado"]:checked {{ background-color: {t['up']}; color: {t['ac']}; border-color: transparent; }}
QPushButton[kind="tile"] {{ background-color: {t['pan']}; border-radius: 10px; text-align: left; padding: 0; }}
QPushButton[kind="tile"]:hover {{ background-color: {t['up']}; }}
QPushButton[kind="tile"]:checked {{ border-color: {t['ac']}; }}
QPushButton[kind="vacio"] {{ background-color: transparent; border-radius: 10px; text-align: left; padding: 0; }}
QPushButton[kind="vacio"]:hover {{ background-color: {t['up']}; }}
QPushButton[kind="vacio"]:checked {{ background-color: {t['up']}; border-color: {t['ac']}; }}
QPushButton[icono="true"] {{ padding: 0; }}
QPushButton::menu-indicator {{ image: none; width: 0; }}
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QDateEdit, QTimeEdit {{ background-color: {t['up']}; color: {t['ink']};
    border: 1px solid transparent; border-radius: 8px; padding: 0 10px; min-height: 34px;
    selection-background-color: {t['ac']}; selection-color: {t['on']}; }}
QTextEdit, QPlainTextEdit, QTextBrowser {{ background-color: {t['up']}; color: {t['ink']}; border: 1px solid transparent;
    border-radius: 8px; padding: 7px 9px; selection-background-color: {t['ac']}; selection-color: {t['on']}; }}
QTextEdit[plano="true"], QPlainTextEdit[plano="true"], QTextBrowser[plano="true"], QLineEdit[plano="true"] {{
    background-color: transparent; border: 0; padding: 0; }}
QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{ border-color: {t['ac']}; }}
QLineEdit[plano="true"]:focus, QTextEdit[plano="true"]:focus, QPlainTextEdit[plano="true"]:focus {{ border-color: transparent; }}
QComboBox QAbstractItemView {{ background-color: {t['pan']}; color: {t['ink']}; border: 1px solid {t['hair']}; outline: 0;
    selection-background-color: {t['ac']}; selection-color: {t['on']}; padding: 4px; }}
QComboBox::drop-down {{ border: 0; width: 24px; }}
QComboBox::down-arrow {{ image: url("{down}"); width: 12px; height: 12px; }}
QSpinBox::up-button, QDoubleSpinBox::up-button, QDateEdit::up-button, QTimeEdit::up-button,
QSpinBox::down-button, QDoubleSpinBox::down-button, QDateEdit::down-button, QTimeEdit::down-button {{ border: 0; width: 18px; background: transparent; }}
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow, QDateEdit::up-arrow, QTimeEdit::up-arrow {{ image: url("{up_}"); width: 10px; height: 10px; }}
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow, QDateEdit::down-arrow, QTimeEdit::down-arrow {{ image: url("{down}"); width: 10px; height: 10px; }}
QListWidget, QListView, QTreeWidget, QTreeView, QTableWidget, QTableView {{ background-color: transparent; border: 0; outline: 0;
    alternate-background-color: {t['pan']}; gridline-color: {t['hair']}; }}
QListWidget::item, QTreeWidget::item, QTreeView::item, QListView::item {{ padding: 6px 8px; border-radius: 7px; }}
QTableWidget::item {{ padding: 4px 8px; }}
QTreeView::branch {{ background: transparent; }}
QListWidget::item:hover, QTreeWidget::item:hover, QListView::item:hover, QTreeView::item:hover {{ background-color: {t['pan']}; }}
QListWidget::item:selected, QTreeWidget::item:selected, QTreeView::item:selected, QListView::item:selected, QTableWidget::item:selected {{
    background-color: {t['up']}; color: {t['ac']}; }}
QHeaderView {{ background-color: transparent; }}
QHeaderView::section {{ background-color: transparent; color: {t['dim']}; border: 0; padding: 6px 8px; font-weight: 700; }}
QTabBar {{ background: transparent; }}
QTabBar::tab {{ background: transparent; color: {t['dim']}; border-radius: 8px; padding: 7px 10px; margin: 5px 2px; }}
QTabBar::tab:selected {{ background-color: {t['up']}; color: {t['ac']}; font-weight: 700; }}
QTabBar::tab:hover:!selected {{ color: {t['ink']}; }}
QTabBar::close-button {{ image: url("{x}"); subcontrol-position: right; margin: 2px; border-radius: 4px; }}
QTabBar::close-button:hover {{ background-color: {t['up2']}; }}
QTabBar QToolButton {{ background-color: {t['up']}; border-radius: 6px; }}
QTabWidget::pane {{ border: 0; }}
QToolButton {{ background-color: transparent; border: 0; border-radius: 7px; padding: 4px; }}
QToolButton:hover {{ background-color: {t['up']}; }}
QScrollArea {{ border: 0; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 0; }}
QScrollBar::handle {{ background-color: {t['up2']}; border-radius: 4px; min-height: 30px; min-width: 30px; margin: 1px; }}
QScrollBar::handle:hover {{ background-color: {t['line']}; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ background: none; border: 0; width: 0; height: 0; }}
QSlider:horizontal {{ min-height: 20px; }}
QSlider::groove:horizontal {{ height: 4px; background-color: {t['up2']}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background-color: {t['ac']}; border-radius: 2px; }}
QSlider[centro="true"]::sub-page:horizontal {{ background-color: {t['up2']}; }}
QSlider::handle:horizontal {{ background-color: {t['ac']}; width: 14px; height: 14px; margin: -5px 0; border-radius: 7px; }}
QSlider::groove:vertical {{ width: 4px; background-color: {t['up2']}; border-radius: 2px; }}
QSlider::handle:vertical {{ background-color: {t['ac']}; width: 14px; height: 14px; margin: 0 -5px; border-radius: 7px; }}
QProgressBar {{ background-color: {t['up2']}; border: 0; border-radius: 3px; max-height: 6px; min-height: 6px; color: transparent; }}
QProgressBar::chunk {{ background-color: {t['ac']}; border-radius: 3px; }}
QCheckBox, QRadioButton {{ spacing: 8px; }}
QCheckBox::indicator, QRadioButton::indicator {{ width: 17px; height: 17px; border: 1px solid {t['line']}; background-color: {t['up']}; border-radius: 5px; }}
QRadioButton::indicator {{ border-radius: 9px; }}
QCheckBox::indicator:checked {{ background-color: {t['ac']}; border-color: {t['ac']}; image: url("{ok}"); }}
QRadioButton::indicator:checked {{ background-color: {t['ac']}; border-color: {t['ac']}; }}
QMenu {{ background-color: {t['pan']}; border: 1px solid {t['hair']}; border-radius: 8px; padding: 6px; }}
QMenu::item {{ padding: 7px 22px 7px 12px; border-radius: 6px; }}
QMenu::item:selected {{ background-color: {t['ac']}; color: {t['on']}; }}
QMenu::item:disabled {{ color: {t['dim']}; }}
QMenu::separator {{ height: 1px; background: {t['hair']}; margin: 5px 6px; }}
QMenu::icon {{ padding-left: 8px; }}
QMenuBar {{ background: transparent; }}
QMenuBar::item {{ padding: 5px 9px; border-radius: 6px; }}
QMenuBar::item:selected {{ background-color: {t['up']}; }}
QToolTip {{ background-color: {t['pan']}; color: {t['ink']}; border: 1px solid {t['hair']}; padding: 5px 8px; }}
QSplitter::handle {{ background-color: {t['hair']}; }}
QMessageBox {{ background-color: {t['bg']}; }}
"""


def _palette(t: dict) -> QPalette:
    p = QPalette()
    for role, key in ((QPalette.Window, "bg"), (QPalette.WindowText, "ink"), (QPalette.Base, "pan"),
                      (QPalette.AlternateBase, "up"), (QPalette.Text, "ink"), (QPalette.Button, "up"),
                      (QPalette.ButtonText, "ink"), (QPalette.Highlight, "ac"), (QPalette.HighlightedText, "on"),
                      (QPalette.ToolTipBase, "pan"), (QPalette.ToolTipText, "ink"), (QPalette.PlaceholderText, "dim"),
                      (QPalette.Link, "alt"), (QPalette.BrightText, "alt")):
        p.setColor(role, QColor(t[key]))
    return p


def apply(theme_name: str = None, font_size_: int = None):
    global _current, _font_size
    if theme_name in THEMES:
        _current = theme_name
    if font_size_:
        _font_size = int(font_size_)
    t = THEMES[_current]
    app = QApplication.instance()
    app.setPalette(_palette(t))
    f = QFont(_family)
    f.setPixelSize(_font_size)
    f.setStyleHint(QFont.Monospace)
    app.setFont(f)
    app.setStyleSheet(build_qss(t, _font_size))
    manager.changed.emit(_current)
