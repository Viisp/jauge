"""Tokens et feuille de style. Neutres graphite, un seul accent (vermillon, le voyant REC)."""


class C:
    bg = "#141414"
    side = "#0f0f0f"
    surface = "#1a1a1a"
    raised = "#232323"
    hover = "#2b2b2b"
    line = "#2a2a2a"
    line2 = "#383838"
    t1 = "#ececec"
    t2 = "#a3a3a3"
    t3 = "#8f8f8f"        # contraste ≥ 4,5 sur tous les fonds
    off = "#5a5a5a"
    accent = "#f2542d"
    on_accent = "#141414"


SANS = '"Segoe UI Variable Text", "Segoe UI"'
MONO = '"Cascadia Mono", Consolas'

QSS = f"""
* {{ font-family: {SANS}; font-size: 13px; color: {C.t1}; outline: 0; }}
QMainWindow, QWidget#root {{ background: {C.bg}; }}
QToolTip {{ background: {C.raised}; color: {C.t1}; border: 1px solid {C.line2}; padding: 4px 8px; }}

QLabel {{ background: transparent; }}
QLabel#h1 {{ font-size: 24px; font-weight: 600; }}
QLabel#section {{ font-size: 14px; font-weight: 600; }}
QLabel#item {{ font-weight: 500; }}
QLabel#value {{ font-size: 18px; font-weight: 500; }}
QLabel#big {{ font-size: 52px; font-weight: 600; }}
QLabel#warn {{ color: {C.accent}; font-size: 12px; }}
QLabel#h2 {{ font-size: 13px; font-weight: 500; }}
QLabel#muted {{ color: {C.t2}; }}
QLabel#faint {{ color: {C.t3}; font-size: 12px; }}
QLabel#mono {{ font-family: {MONO}; font-size: 12px; color: {C.t2}; }}
QLabel#stat {{ font-family: {MONO}; font-size: 24px; font-weight: 500; }}
QLabel#quote {{ font-size: 15px; line-height: 150%; }}

QFrame#line {{ background: transparent; border: 0; border-bottom: 1px solid #242424; }}
QFrame#panel {{ background: {C.surface}; border: 0; border-left: 1px solid {C.line}; }}
QFrame#well {{ background: #121212; border: 0; border-radius: 5px; }}
QFrame#block {{ background: {C.surface}; border: 0; border-radius: 6px; }}
QFrame#kv {{ background: transparent; border: 0; border-top: 1px solid {C.line}; }}
QFrame#foot {{ background: {C.bg}; border: 0; border-top: 1px solid {C.line}; }}
QFrame#dialog {{ background: {C.surface}; border: 1px solid {C.line2}; border-radius: 6px; }}

QWidget#sidebar {{ background: {C.side}; border-right: 1px solid {C.line}; }}
QFrame#card {{ background: {C.surface}; border: 1px solid {C.line}; border-radius: 6px; }}
QFrame#divider {{ background: {C.line}; border: 0; }}
QFrame#popup {{ background: {C.surface}; border: 1px solid {C.line2}; border-radius: 6px; }}

QPushButton {{ border: 1px solid transparent; border-radius: 4px; padding: 0 14px; min-height: 36px; }}
QPushButton#primary {{ background: {C.t1}; color: {C.on_accent}; font-weight: 500; }}
QPushButton#primary:hover {{ background: #ffffff; }}
QPushButton#primary:pressed {{ background: {C.t2}; }}
QPushButton#record {{ background: {C.raised}; border: 1px solid {C.line2}; font-weight: 500; }}
QPushButton#record:hover {{ background: {C.hover}; }}
QPushButton#record:pressed {{ background: {C.accent}; border-color: {C.accent}; color: {C.on_accent}; }}
QPushButton#secondary {{ background: {C.raised}; border: 1px solid {C.line2}; }}
QPushButton#secondary:hover {{ background: {C.hover}; }}
QPushButton#ghost {{ background: transparent; color: {C.t2}; }}
QPushButton#ghost:hover {{ background: {C.raised}; color: {C.t1}; }}
QPushButton#danger {{ background: transparent; color: {C.accent}; }}
QPushButton#danger:hover {{ background: {C.raised}; }}
QPushButton:focus {{ border: 1px solid {C.t2}; }}
QPushButton:disabled {{ color: {C.off}; }}

QPushButton#nav {{ background: transparent; color: {C.t2}; text-align: left; padding: 0 9px;
    min-height: 34px; border-radius: 4px; border: 1px solid transparent; }}
QPushButton#nav:hover {{ background: {C.surface}; color: {C.t1}; }}
QPushButton#nav:checked {{ background: {C.raised}; color: #ffffff; }}

QPushButton#search {{ background: transparent; color: {C.t3}; border: 1px solid {C.line}; border-radius: 4px;
    text-align: left; padding: 0 10px; min-height: 32px; font-size: 12px; }}
QPushButton#search:hover {{ border-color: {C.line2}; color: {C.t1}; }}
QPushButton#link {{ background: transparent; border: 1px solid transparent; padding: 0 4px; min-height: 30px; font-weight: 500; }}
QPushButton#link:hover {{ color: #ffffff; text-decoration: underline; }}

QFrame#seg {{ background: {C.bg}; border: 1px solid {C.line}; border-radius: 5px; }}
QPushButton#segbtn {{ background: transparent; color: {C.t2}; border: 1px solid transparent;
    border-radius: 4px; min-height: 28px; padding: 0 14px; }}
QPushButton#segbtn:hover {{ color: {C.t1}; }}
QPushButton#segbtn:checked {{ color: {C.t1}; }}
QFrame#segthumb {{ background: {C.raised}; border: 1px solid {C.line2}; border-radius: 4px; }}

QComboBox {{ background: {C.raised}; border: 1px solid {C.line2}; border-radius: 4px;
    padding: 0 32px 0 12px; min-height: 36px; min-width: 260px; }}
QComboBox:hover {{ background: {C.hover}; }}
QComboBox:focus {{ border: 1px solid {C.t2}; }}
QComboBox::drop-down {{ border: 0; width: 0; }}
QComboBox QAbstractItemView {{ background: {C.raised}; border: 1px solid {C.line2}; border-radius: 4px;
    padding: 4px; selection-background-color: {C.hover}; selection-color: {C.t1}; outline: 0; }}
QComboBox QAbstractItemView::item {{ min-height: 32px; padding: 0 8px; border-radius: 3px; }}

QLineEdit {{ background: {C.bg}; border: 1px solid {C.line2}; border-radius: 4px; padding: 0 12px;
    min-height: 36px; selection-background-color: {C.hover}; }}
QLineEdit:focus {{ border: 1px solid {C.t2}; }}
QLineEdit#search {{ background: transparent; border: 0; font-size: 15px; padding: 0 4px; min-height: 40px; }}
QPlainTextEdit {{ background: {C.bg}; border: 1px solid {C.line2}; border-radius: 4px; padding: 8px 10px;
    selection-background-color: {C.hover}; }}
QPlainTextEdit:focus {{ border: 1px solid {C.t2}; }}

QSlider::groove:horizontal {{ height: 4px; background: {C.line2}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {C.t1}; border-radius: 2px; }}
QSlider::handle:horizontal {{ background: {C.t1}; width: 16px; height: 16px; margin: -6px 0; border-radius: 8px; }}
QSlider::handle:horizontal:hover {{ background: #ffffff; }}
QSlider:disabled {{ }}
QSlider::handle:horizontal:disabled {{ background: {C.off}; }}
QSlider::sub-page:horizontal:disabled {{ background: {C.off}; }}
QProgressBar {{ background: {C.line}; border: 0; border-radius: 2px; }}
QProgressBar::chunk {{ background: {C.t1}; border-radius: 2px; }}

QListView {{ background: transparent; border: 0; }}
QScrollArea {{ background: transparent; border: 0; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {C.line2}; border-radius: 3px; min-height: 32px; }}
QScrollBar::handle:vertical:hover {{ background: {C.t3}; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ height: 0; background: none; }}

QMenu {{ background: {C.raised}; border: 1px solid {C.line2}; border-radius: 4px; padding: 4px; }}
QMenu::item {{ padding: 8px 16px; border-radius: 3px; }}
QMenu::item:selected {{ background: {C.hover}; }}
QMenu::separator {{ height: 1px; background: {C.line}; margin: 4px 8px; }}
"""

