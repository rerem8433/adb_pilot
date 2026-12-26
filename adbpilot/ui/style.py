from PySide6.QtCore import QByteArray, QEvent, QObject, QSize, Qt
from PySide6.QtGui import QIcon, QImage, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QHeaderView

THEMES = {
    # Sombre moderne (par défaut)
    "dark": {
        "header": "#13161c", "bg": "#0f1115", "panel": "#13161c", "row": "#13161c",
        "row_alt": "#13161c", "sel": "#1a2a47", "text": "#e6e8ee", "muted": "#8b93a3",
        "border": "#232733", "border2": "#2c3240", "btn": "#1b1f28", "btn_hover": "#242a36",
        "accent": "#3b82f6", "accent_hover": "#5b97f8", "title": "#c9d2e3", "header_text": "#e6e8ee",
        "input": "#161920", "tab": "#1b1f28", "tab_sel": "#2a3140", "tab_sel_text": "#ffffff",
        "console": "#0b0d11", "card": "#181c24", "nav_sel": "#1b2a45", "hover": "#1c2029",
        "pill": "#1c212b", "pill_text": "#b6bfce", "danger": "#dc2626", "ok": "#22c55e", "status": "#0d0f13",
        "green_bg": "#16241c", "green_border": "#234a33", "green_sub": "#9fb8a8", "frame": "#2563eb",
    },
    # Clair
    "blue": {
        "header": "#ffffff", "bg": "#f4f5f8", "panel": "#ffffff", "row": "#ffffff",
        "row_alt": "#ffffff", "sel": "#e4edfd", "text": "#141821", "muted": "#5d6576",
        "border": "#e1e4ea", "border2": "#d3d8e1", "btn": "#ffffff", "btn_hover": "#eef2f8",
        "accent": "#2563eb", "accent_hover": "#3b76ee", "title": "#3a4253", "header_text": "#141821",
        "input": "#ffffff", "tab": "#ffffff", "tab_sel": "#e4edfd", "tab_sel_text": "#141821",
        "console": "#ffffff", "card": "#f7f8fb", "nav_sel": "#e4edfd", "hover": "#f2f5fa",
        "pill": "#eef1f6", "pill_text": "#3a4253", "danger": "#dc2626", "ok": "#16a34a", "status": "#ffffff",
        "green_bg": "#ecf8f0", "green_border": "#bfe5cc", "green_sub": "#3f6b50", "frame": "#2563eb",
    },
}

_current = THEMES["dark"]
_theme_name = "dark"
MONO = '"JetBrains Mono", "DejaVu Sans Mono", "Ubuntu Mono", "Cascadia Mono", Consolas, Menlo, monospace'


def colors():
    return _current


def is_dark():
    return _theme_name == "dark"


ACCENT, ACCENT_LINE = "#3b82f6", "#3b82f6"


def load_fonts():
    """Inter (interface) et JetBrains Mono (IP, paquets, console), livrées avec l'appli."""
    from pathlib import Path
    from PySide6.QtGui import QFont, QFontDatabase
    from PySide6.QtWidgets import QApplication
    d = Path(__file__).resolve().parent.parent / "data" / "fonts"
    ok = False
    for f in sorted(d.glob("*.ttf")):
        if QFontDatabase.addApplicationFont(str(f)) >= 0 and f.name.startswith("Inter"):
            ok = True
    app = QApplication.instance()
    if ok and app is not None:
        f = QFont("Inter")
        f.setPointSizeF(10)
        f.setHintingPreference(QFont.PreferNoHinting)
        f.setStyleStrategy(QFont.PreferAntialias)
        app.setFont(f)


def mono_font(pt=9.5):
    from PySide6.QtGui import QFont
    f = QFont("JetBrains Mono")
    f.setStyleHint(QFont.Monospace)
    f.setPointSizeF(pt)
    return f


def _indicator_files():
    from ..config import CACHE_DIR
    d = CACHE_DIR / "ui"
    d.mkdir(parents=True, exist_ok=True)
    check = d / "check2.svg"
    dot = d / "dot2.svg"
    dash = d / "dash2.svg"
    check.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16"><path d="M3.8 8.4l2.7 2.7 5.7-6.2" '
                     'fill="none" stroke="#ffffff" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>', encoding="utf-8")
    dot.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16"><circle cx="8" cy="8" r="3.4" fill="#ffffff"/></svg>', encoding="utf-8")
    dash.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16"><path d="M4.5 8h7" stroke="#ffffff" stroke-width="2.2" stroke-linecap="round"/></svg>', encoding="utf-8")
    chev = d / ("chev_%s.svg" % _theme_name)
    chev.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="M6 9l6 6 6-6" fill="none" stroke="%s" '
                    'stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/></svg>' % _current["muted"], encoding="utf-8")
    return check.as_posix(), dot.as_posix(), dash.as_posix(), chev.as_posix()


def qss(name: str) -> str:
    global _current, _theme_name
    _theme_name = name if name in THEMES else "dark"
    c = THEMES[_theme_name]
    _current = c
    try:
        check, dot, dash, chev = _indicator_files()
    except OSError:
        check = dot = dash = chev = ""
    return f"""
    QWidget {{ color: {c['text']}; font-size: 10pt; }}
    QMainWindow, #central, QDialog {{ background: {c['bg']}; }}
    #muted, .muted {{ color: {c['muted']}; }}

    /* --- cases et boutons radio --- */
    QCheckBox::indicator, QTableView::indicator, QListWidget::indicator, QGroupBox::indicator {{
        width: 15px; height: 15px; border: 1.5px solid {c['frame']}; background: transparent; border-radius: 5px; }}
    QCheckBox::indicator:checked, QTableView::indicator:checked, QListWidget::indicator:checked, QGroupBox::indicator:checked {{
        background: {c['accent']}; border-color: {c['accent']}; image: url({check}); }}
    QCheckBox::indicator:indeterminate {{ background: {c['accent']}; border-color: {c['accent']}; image: url({dash}); }}
    QCheckBox::indicator:hover, QTableView::indicator:hover {{ border-color: {c['accent']}; }}
    QRadioButton::indicator {{ width: 15px; height: 15px; border: 1.5px solid {c['frame']}; background: transparent; border-radius: 8px; }}
    QRadioButton::indicator:checked {{ background: {c['accent']}; border-color: {c['accent']}; image: url({dot}); }}
    QRadioButton, QCheckBox {{ spacing: 8px; }}

    /* --- barre latérale --- */
    #sidebar {{ background: {c['header']}; border-right: 1px solid {c['border']}; }}
    #logoA {{ font-size: 15pt; font-weight: 400; color: {c['title']}; }}
    #logoB {{ font-size: 15pt; font-weight: 700; color: {c['text']}; }}
    #verBadge {{ font-size: 8pt; color: {c['muted']}; background: {c['btn']}; border: 1px solid {c['frame']};
                 border-radius: 6px; padding: 1px 6px; }}
    QPushButton#nav {{ background: transparent; border: none; border-radius: 9px; text-align: left;
                       padding: 0px 12px; color: {'#a3abba' if _theme_name == 'dark' else '#4a5263'}; font-weight: 500; min-height: 38px; }}
    QPushButton#nav:hover {{ background: {c['hover']}; }}
    QPushButton#nav:checked {{ background: {c['nav_sel']}; color: {c['text']}; font-weight: 600; }}
    #navCount {{ color: {c['muted']}; font-size: 8.5pt; background: transparent; }}
    QFrame#devCard {{ background: {c['card']}; border: 1px solid {c['frame']}; border-radius: 12px; }}
    QFrame#devCard QLabel {{ background: transparent; }}
    #devState {{ color: {c['muted']}; font-size: 8pt; font-weight: 600; letter-spacing: 0.5px; }}
    #deviceName {{ font-size: 11pt; font-weight: 600; color: {c['text']}; }}
    #deviceNameOff {{ font-size: 11pt; font-weight: 600; color: {c['muted']}; }}
    #devModel {{ color: {c['muted']}; font-size: 9pt; }}
    #devAddr {{ color: {c['muted']}; font-family: {MONO}; font-size: 8.5pt; }}
    #ramLbl {{ color: {c['muted']}; font-size: 8.5pt; }}
    #ramVal {{ color: {c['title']}; font-size: 8.5pt; }}
    QPushButton#cardMini {{ background: {c['btn']}; border: 1px solid {c['frame']}; border-radius: 8px;
                            padding: 0px 8px; min-height: 28px; font-size: 9pt; color: {c['title']}; }}
    QPushButton#cardMini:hover {{ background: {c['btn_hover']}; }}
    QPushButton#cardMini:disabled {{ color: {c['muted']}; }}

    /* --- barre du haut --- */
    #topbar {{ background: {c['bg']}; border-bottom: 1px solid {c['border']}; }}
    QLineEdit#search {{ background: {c['input']}; border: 1px solid {c['frame']}; border-radius: 10px;
                        padding: 0px 10px; min-height: 36px; }}
    QLineEdit#search:focus {{ border-color: {c['accent']}; }}
    QFrame#connGroup {{ background: {c['input']}; border: 1px solid {c['frame']}; border-radius: 10px; }}
    QFrame#connGroup QLineEdit {{ background: transparent; border: none; font-family: {MONO}; font-size: 9.5pt;
                                  padding: 0px 10px; min-height: 34px; }}
    QFrame#connGroup QComboBox {{ background: transparent; border: none; border-left: 1px solid {c['frame']};
                                  border-radius: 0px; color: {c['muted']}; padding: 0px 6px 0px 10px; min-height: 34px; }}
    #connSep {{ background: {c['frame']}; }}
    QToolButton#hdr {{ border: none; background: transparent; padding: 5px; border-radius: 8px; }}
    QToolButton#hdr:hover {{ background: {c['hover']}; }}
    QToolButton#hdr::menu-indicator {{ image: none; }}
    QPushButton#scanBtn {{ background: {c['btn']}; border: 1px solid {c['frame']}; border-radius: 10px;
                           padding: 0px 14px; font-weight: 500; min-height: 36px; }}
    QPushButton#scanBtn:hover {{ background: {c['btn_hover']}; }}
    QPushButton#goBtn {{ background: {c['accent']}; color: #ffffff; border: none; border-radius: 10px;
                         padding: 0px 18px; font-weight: 600; min-height: 38px; }}
    QPushButton#goBtn:hover {{ background: {c['accent_hover']}; }}
    QPushButton#goBtn:disabled {{ background: {c['border2']}; color: {c['muted']}; }}
    QPushButton#goBtn[disconnect="true"] {{ background: {c['btn']}; color: {c['text']}; border: 1px solid {c['frame']}; }}

    /* --- titres de page --- */
    #pageTitle {{ font-size: 16pt; font-weight: 700; }}
    #pageSub {{ color: {c['muted']}; font-size: 9.5pt; }}
    QFrame#segment {{ background: {c['input']}; border: 1px solid {c['frame']}; border-radius: 10px; }}
    QPushButton#segBtn {{ background: transparent; border: none; border-radius: 7px; padding: 0px 12px;
                          min-height: 28px; color: {c['muted']}; font-weight: 500; }}
    QPushButton#segBtn:hover {{ color: {c['text']}; }}
    QPushButton#segBtn:checked {{ background: {c['tab_sel']}; color: {c['tab_sel_text']}; font-weight: 600; }}

    /* --- boutons --- */
    QPushButton {{ background: {c['btn']}; border: 1px solid {c['frame']}; padding: 6px 12px; border-radius: 8px; }}
    QPushButton:hover {{ background: {c['btn_hover']}; }}
    QPushButton:pressed {{ background: {c['sel']}; }}
    QPushButton:disabled {{ color: {c['muted']}; }}
    QPushButton:checked {{ background: {c['sel']}; border-color: {c['accent']}; }}
    QPushButton#accent, QPushButton#cardBtn {{ background: {c['accent']}; color: #ffffff; border: none; font-weight: 600; }}
    QPushButton#accent:hover, QPushButton#cardBtn:hover {{ background: {c['accent_hover']}; }}
    QPushButton#accent:disabled, QPushButton#cardBtn:disabled {{ background: {c['border2']}; color: {c['muted']}; }}
    QPushButton#accentSoft {{ background: {c['sel']}; color: {c['text']}; border: 1px solid {c['accent']}; }}
    QPushButton#accentSoft:hover {{ background: {c['nav_sel']}; }}
    QPushButton#danger {{ background: {c['danger']}; color: #ffffff; border: none; font-weight: 600; }}
    QPushButton#danger:hover {{ background: #ef4444; }}
    QPushButton#dashed {{ background: {c['input']}; border: 1px solid {c['frame']}; border-radius: 10px;
                          min-height: 40px; font-weight: 500; }}
    QPushButton#dashed:hover {{ border-color: {c['accent']}; }}
    QPushButton#toolItem {{ background: transparent; border: none; border-radius: 8px; text-align: left;
                            padding: 0px 10px; min-height: 38px; }}
    QPushButton#toolItem:hover {{ background: {c['hover']}; }}
    QFrame#toolList {{ background: {c['panel']}; border: 1px solid {c['frame']}; border-radius: 12px; }}
    QPushButton#debloat {{ background: {c['green_bg']}; border: 1px solid {c['green_border']}; border-radius: 12px;
                           padding: 12px; text-align: left; }}
    QPushButton#debloat:hover {{ border-color: #3ddc84; }}
    #greenSub {{ color: {c['green_sub']}; font-size: 9pt; }}
    QPushButton#tcpipBtn {{ font-size: 9pt; padding: 2px 8px; border-radius: 8px; }}
    QPushButton#phoneKey {{ padding: 3px 6px; font-size: 8pt; min-width: 34px; }}
    QToolButton#small, QPushButton#small {{ padding: 0px; }}
    QToolButton {{ border-radius: 8px; }}

    /* --- barre de sélection flottante --- */
    QFrame#selBar {{ background: {'#1f2430' if _theme_name == 'dark' else '#ffffff'}; border: 1px solid {c['border2']}; border-radius: 12px; }}
    QFrame#selBar QLabel {{ background: transparent; font-weight: 600; }}
    QFrame#selBar QPushButton {{ background: {'#2a3140' if _theme_name == 'dark' else '#eef1f6'}; border: none; border-radius: 8px;
                                 padding: 0px 12px; min-height: 32px; }}
    QFrame#selBar QPushButton:hover {{ background: {'#343c4e' if _theme_name == 'dark' else '#e2e7ef'}; }}
    QFrame#selBar QPushButton#danger {{ background: {c['danger']}; color: #fff; font-weight: 600; }}
    QFrame#selBar QPushButton#danger:hover {{ background: #ef4444; }}
    QFrame#selBar QToolButton {{ background: transparent; border: none; }}
    QFrame#selBar QPushButton::menu-indicator, QPushButton#scanBtn::menu-indicator {{ image: none; width: 0px; }}
    #selSep {{ background: {c['border2']}; }}

    /* --- Store --- */
    #storeBody {{ background: {c['bg']}; }}
    #storeSection {{ font-size: 13pt; font-weight: 700; padding: 10px 2px 2px 2px; color: {c['text']}; }}
    QFrame#storeCard {{ background: {c['panel']}; border: 1px solid {c['frame']}; border-radius: 14px; }}
    QFrame#storeCard:hover {{ border: 1px solid {c['accent']}; }}
    QFrame#storeCard QLabel {{ background: transparent; border: none; }}
    #cardTitle {{ font-size: 12pt; font-weight: 700; }}
    #cardSub {{ font-size: 8.5pt; color: {c['muted']}; }}
    #cardDesc {{ font-size: 9pt; color: {c['text']}; }}
    #cardState {{ font-size: 9pt; }}
    QPushButton#cardBtn {{ border-radius: 15px; padding: 6px 16px; min-height: 18px; }}
    QToolButton#cardGhost {{ background: transparent; color: {c['text']}; border: 1px solid {c['frame']};
                             border-radius: 14px; padding: 5px 12px; }}
    QToolButton#cardGhost:hover {{ border-color: {c['accent']}; }}
    QToolButton#cardGhost::menu-indicator {{ image: none; }}
    QPushButton#chip {{ background: transparent; border: 1px solid {c['frame']}; border-radius: 15px; padding: 5px 14px; }}
    QPushButton#chip:checked {{ background: {c['accent']}; color: #ffffff; border-color: {c['accent']}; font-weight: 600; }}

    /* --- champs --- */
    QScrollArea {{ background: transparent; border: none; }}
    QScrollArea > QWidget > QWidget {{ background: transparent; }}
    QListWidget {{ background: {c['input']}; border: 1px solid {c['frame']}; border-radius: 10px; padding: 4px; }}
    QListWidget::item {{ border-radius: 6px; padding: 4px; }}
    QListWidget::item:selected {{ background: {c['sel']}; color: {c['text']}; }}
    QLineEdit, QComboBox, QSpinBox, QPlainTextEdit, QTextEdit {{ background: {c['input']}; border: 1px solid {c['frame']};
                border-radius: 8px; padding: 5px 8px; selection-background-color: {c['accent']}; selection-color: #ffffff; }}
    QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QPlainTextEdit:focus {{ border-color: {c['accent']}; }}
    QComboBox::drop-down {{ border: none; width: 22px; }}
    QComboBox::down-arrow {{ image: url({chev}); width: 12px; height: 12px; }}
    QComboBox QAbstractItemView {{ background: {c['panel']}; border: 1px solid {c['border2']}; border-radius: 8px;
                                   selection-background-color: {c['sel']}; selection-color: {c['text']}; padding: 4px; outline: 0; }}
    #console {{ background: {c['console']}; font-family: {MONO}; font-size: 9.5pt; border: 1px solid {c['frame']};
                border-radius: 10px; padding: 6px; }}
    #consoleInput {{ font-family: {MONO}; border: none; border-bottom: 1px solid {c['border2']}; border-radius: 0px; background: transparent; }}

    /* --- tableaux --- */
    QTableView {{ background: {c['panel']}; alternate-background-color: {c['row_alt']}; gridline-color: transparent;
                  border: 1px solid {c['frame']}; border-radius: 12px; selection-background-color: {c['sel']};
                  selection-color: {c['text']}; outline: 0; }}
    QTableView::item {{ border-bottom: 1px solid {'#1b1e26' if _theme_name == 'dark' else '#eef0f4'}; padding-left: 6px; }}
    QTableView::item:hover {{ background: {c['hover']}; }}
    QTableView::item:selected {{ background: {c['sel']}; }}
    QHeaderView {{ background: transparent; border: none; }}
    QHeaderView::section {{ background: {c['panel']}; color: {c['muted']}; border: none; padding: 8px 6px;
                            font-size: 8pt; font-weight: 600; border-bottom: 1px solid {c['border']}; }}
    QHeaderView::section:horizontal:first {{ border-top-left-radius: 12px; }}
    QHeaderView::section:horizontal:last {{ border-top-right-radius: 12px; }}
    QHeaderView::section:horizontal {{ border-right: 1px solid {c['border2']}; }}
    QHeaderView::section:horizontal:last {{ border-right: none; }}
    QHeaderView::section:horizontal:hover {{ color: {c['text']}; }}
    QTableCornerButton::section {{ background: {c['panel']}; border: none; }}

    QProgressBar {{ border: none; background: {c['border2']}; border-radius: 3px; max-height: 6px; text-align: center; font-size: 1px; }}
    QProgressBar::chunk {{ background: {c['accent']}; border-radius: 3px; }}
    QGroupBox {{ background: {c['panel']}; border: 1px solid {c['frame']}; border-radius: 12px; margin-top: 18px;
                 padding: 14px 10px 10px 10px; font-weight: 600; }}
    QGroupBox::title {{ subcontrol-origin: margin; left: 12px; top: 2px; color: {c['muted']}; }}
    QGroupBox QLabel, QGroupBox QCheckBox, QGroupBox QRadioButton {{ font-weight: 400; }}

    QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
    QScrollBar::handle:vertical {{ background: {c['border2']}; min-height: 30px; border-radius: 4px; }}
    QScrollBar::handle:vertical:hover {{ background: {c['muted']}; }}
    QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
    QScrollBar::handle:horizontal {{ background: {c['border2']}; min-width: 30px; border-radius: 4px; }}
    QScrollBar::add-line, QScrollBar::sub-line {{ width: 0px; height: 0px; }}
    QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}

    QStatusBar {{ background: {c['status']}; color: {c['muted']}; border-top: 1px solid {c['border']}; font-size: 9pt; }}
    QStatusBar QLabel {{ color: {c['muted']}; font-size: 9pt; }}
    QStatusBar::item {{ border: none; }}
    QToolTip {{ background: {c['panel']}; color: {c['text']}; border: 1px solid {c['border2']}; padding: 6px; border-radius: 6px; }}
    QMenu {{ background: {c['panel']}; border: 1px solid {c['border2']}; border-radius: 10px; padding: 6px; }}
    QMenu::item {{ padding: 6px 22px 6px 12px; border-radius: 6px; }}
    QMenu::item:selected {{ background: {c['sel']}; }}
    QMenu::separator {{ height: 1px; background: {c['border']}; margin: 4px 6px; }}
    QTabWidget::pane {{ border: 1px solid {c['border']}; border-radius: 10px; background: {c['panel']}; top: -1px; }}
    QTabBar::tab {{ background: transparent; border: none; padding: 6px 14px; margin-right: 2px; color: {c['muted']}; border-radius: 7px; }}
    QTabBar::tab:selected {{ background: {c['tab_sel']}; color: {c['tab_sel_text']}; }}
    QTabBar::tab:hover:!selected {{ color: {c['text']}; }}
    QFrame#infoCard {{ background: {c['panel']}; border: 1px solid {c['frame']}; border-radius: 12px; }}
    QFrame#infoCard QLabel {{ background: transparent; }}
    #devSpecs {{ color: {c['muted']}; font-size: 10pt; }}
    """


SVG = {
    "sun": '<circle cx="12" cy="12" r="4.2" fill="none" stroke="{c}" stroke-width="2"/><path d="M12 2.5v2.2M12 19.3v2.2M2.5 12h2.2M19.3 12h2.2M5.3 5.3l1.6 1.6M17.1 17.1l1.6 1.6M5.3 18.7l1.6-1.6M17.1 6.9l1.6-1.6" stroke="{c}" stroke-width="2" stroke-linecap="round"/>',
    "moon": '<path d="M20 14.5A8.5 8.5 0 0 1 9.5 4a8.5 8.5 0 1 0 10.5 10.5z" fill="none" stroke="{c}" stroke-width="2" stroke-linejoin="round"/>',
    "nav_apps": '<path d="M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h6v6h-6z" fill="none" stroke="{c}" stroke-width="1.8" stroke-linejoin="round"/>',
    "nav_store": '<path d="M4 8h16l-1 12H5zM8 8V6a4 4 0 0 1 8 0v2" fill="none" stroke="{c}" stroke-width="1.8" stroke-linejoin="round"/>',
    "nav_tools": '<path d="M14.7 6.3a4 4 0 0 0-5.4 5.4L3 18l3 3 6.3-6.3a4 4 0 0 0 5.4-5.4l-2.5 2.5-2.5-2.5z" fill="none" stroke="{c}" stroke-width="1.8" stroke-linejoin="round"/>',
    "nav_proc": '<path d="M3 12h4l3-8 4 16 3-8h4" fill="none" stroke="{c}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>',
    "nav_console": '<rect x="3.5" y="5" width="17" height="14" rx="2.5" fill="none" stroke="{c}" stroke-width="1.8"/><path d="M8 10l3 2-3 2M13 15h3" fill="none" stroke="{c}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>',
    "nav_settings": '<circle cx="12" cy="12" r="3" fill="none" stroke="{c}" stroke-width="1.8"/><path d="M12 2.8l1.5 2.5 2.9-.6.6 2.9 2.5 1.5-1.3 2.9 1.3 2.9-2.5 1.5-.6 2.9-2.9-.6L12 21.2l-1.5-2.5-2.9.6-.6-2.9-2.5-1.5 1.3-2.9-1.3-2.9 2.5-1.5.6-2.9 2.9.6z" fill="none" stroke="{c}" stroke-width="1.6" stroke-linejoin="round"/>',
    "nav_about": '<circle cx="12" cy="12" r="9" fill="none" stroke="{c}" stroke-width="1.8"/><path d="M12 16v-4.5M12 8h.01" stroke="{c}" stroke-width="2" stroke-linecap="round"/>',
    "screen": '<rect x="3" y="4.5" width="18" height="12" rx="2" fill="none" stroke="{c}" stroke-width="1.8"/><path d="M8 20h8M12 16.5V20" stroke="{c}" stroke-width="1.8" stroke-linecap="round"/>',
    "trash": '<path d="M4 7h16M9 7V4.5h6V7M6 7l1 13h10l1-13M10 11v5M14 11v5" fill="none" stroke="{c}" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/>',
    "download": '<path d="M12 4v11M7 10.5l5 5 5-5M4.5 20h15" fill="none" stroke="{c}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>',
    "upload": '<path d="M12 20V9M7 13.5l5-5 5 5M4.5 4h15" fill="none" stroke="{c}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>',
    "save": '<path d="M5 3.5h11l3 3V20.5H5z" fill="none" stroke="{c}" stroke-width="1.8" stroke-linejoin="round"/><path d="M8 3.5v5h7v-5M8 14h8v6.5H8z" fill="none" stroke="{c}" stroke-width="1.8" stroke-linejoin="round"/>',
    "shield": '<path d="M12 3l-8 3v6c0 5 3.5 8 8 9 4.5-1 8-4 8-9V6z" fill="none" stroke="{c}" stroke-width="1.8" stroke-linejoin="round"/>',
    "chevron": '<path d="M9 6l6 6-6 6" fill="none" stroke="{c}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>',
    "dots": '<circle cx="12" cy="5.5" r="1.7" fill="{c}"/><circle cx="12" cy="12" r="1.7" fill="{c}"/><circle cx="12" cy="18.5" r="1.7" fill="{c}"/>',
    "close": '<path d="M6.5 6.5l11 11M17.5 6.5l-11 11" stroke="{c}" stroke-width="2.4" stroke-linecap="round"/>',
    "detect": '<path d="M5 12.5a10 10 0 0 1 14 0M8.5 16a5 5 0 0 1 7 0M2 9a14 14 0 0 1 20 0" fill="none" stroke="{c}" stroke-width="2" stroke-linecap="round"/><circle cx="12" cy="19.5" r="1.3" fill="{c}"/>',
    "tv": '<rect x="3" y="5" width="18" height="12" rx="2" fill="none" stroke="{c}" stroke-width="1.9"/><path d="M8 21h8M12 17v4" stroke="{c}" stroke-width="1.9" stroke-linecap="round"/>',
    "phone": '<rect x="7" y="2.5" width="10" height="19" rx="2.2" fill="none" stroke="{c}" stroke-width="1.9"/><path d="M11 18h2" stroke="{c}" stroke-width="1.9" stroke-linecap="round"/>',
    "folder": '<path d="M3 6h6l2 2h10v11H3z" fill="none" stroke="{c}" stroke-width="1.6" stroke-linejoin="round"/>',
    "cloud": '<path d="M7 18h10a4 4 0 0 0 .5-8 6 6 0 0 0-11.4 1.5A3.3 3.3 0 0 0 7 18z" fill="none" stroke="{c}" stroke-width="1.6"/><path d="M12 10v6m-2.5-2.5L12 16l2.5-2.5" fill="none" stroke="{c}" stroke-width="1.6"/>',
    "help": '<circle cx="12" cy="12" r="9" fill="none" stroke="{c}" stroke-width="1.6"/><path d="M9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.7.3-1 .9-1 1.7" fill="none" stroke="{c}" stroke-width="1.6"/><circle cx="12" cy="17" r="1" fill="{c}"/>',
    "refresh": '<path d="M19 12a7 7 0 1 1-2-4.9" fill="none" stroke="{c}" stroke-width="2.2"/><path d="M19 4v4h-4" fill="none" stroke="{c}" stroke-width="2.2"/>',
    "history": '<path d="M5 12a7 7 0 1 0 2-4.9" fill="none" stroke="{c}" stroke-width="2"/><path d="M5 4v4h4" fill="none" stroke="{c}" stroke-width="2"/><path d="M12 8v4l3 2" fill="none" stroke="{c}" stroke-width="2"/>',
    "wifi": '<path d="M2.5 9a14 14 0 0 1 19 0M5.5 12.3a9.5 9.5 0 0 1 13 0M8.6 15.4a5 5 0 0 1 6.8 0" fill="none" stroke="{c}" stroke-width="2" stroke-linecap="round"/><circle cx="12" cy="18.5" r="1.5" fill="{c}"/>',
    "search": '<circle cx="10.5" cy="10.5" r="6" fill="none" stroke="{c}" stroke-width="1.8"/><path d="M15 15l5 5" stroke="{c}" stroke-width="1.8"/>',
    "usb": '<path d="M12 3v14M12 3l-2 3h4zM8 9v3l4 2M16 8v3l-4 2" fill="none" stroke="{c}" stroke-width="1.6"/><circle cx="12" cy="19" r="2" fill="{c}"/>',
    "terminal": '<rect x="3" y="5" width="18" height="14" rx="2" fill="none" stroke="{c}" stroke-width="1.6"/><path d="M7 10l3 2-3 2M12 15h5" fill="none" stroke="{c}" stroke-width="1.6"/>',
    "theme": '<circle cx="12" cy="12" r="8" fill="none" stroke="{c}" stroke-width="1.6"/><path d="M12 4a8 8 0 0 0 0 16z" fill="{c}"/>',
    "app": '<rect x="3" y="3" width="18" height="18" rx="5" fill="{c}"/><path d="M8 15.5a4 4 0 0 1 8 0z" fill="#ffffff"/><circle cx="10.3" cy="13.6" r=".55" fill="{c}"/><circle cx="13.7" cy="13.6" r=".55" fill="{c}"/><path d="M9.2 10.6l.8 1.4M14.8 10.6l-.8 1.4" stroke="#ffffff" stroke-width=".7"/>',
    "debloat": '<rect x="6" y="2" width="12" height="20" rx="2" fill="none" stroke="{c}" stroke-width="1.6"/><path d="M9 9h6M10 12h4M9.5 15h5" stroke="{c}" stroke-width="1.6"/><rect x="2" y="10" width="20" height="5" fill="#24448f"/><text x="12" y="14" font-size="3.6" text-anchor="middle" font-family="sans-serif" font-weight="700" fill="#ffffff">DEBLOAT</text>',
    "logo": '<rect x="1" y="1" width="22" height="22" rx="6" fill="#1e3a7b"/><path d="M6 15.5a6 6 0 0 1 12 0z" fill="#2fd06b"/><circle cx="9.6" cy="13" r=".8" fill="#1e3a7b"/><circle cx="14.4" cy="13" r=".8" fill="#1e3a7b"/><path d="M8 8.5l1.3 2M16 8.5l-1.3 2" stroke="#2fd06b" stroke-width="1"/><path d="M5 18h14" stroke="#7fb8ff" stroke-width="1.4" stroke-linecap="round"/><path d="M7.5 20.3h9" stroke="#7fb8ff" stroke-width="1.1" stroke-linecap="round" opacity=".7"/>',
    "power": '<path d="M12 3v8" stroke="{c}" stroke-width="2.4" stroke-linecap="round"/><path d="M7.2 6.4a7.5 7.5 0 1 0 9.6 0" fill="none" stroke="{c}" stroke-width="2.4" stroke-linecap="round"/>',
    "camera": '<path d="M4 8h3.2l1.6-2.4h6.4L16.8 8H20v11H4z" fill="none" stroke="{c}" stroke-width="1.9" stroke-linejoin="round"/><circle cx="12" cy="13.3" r="3.4" fill="none" stroke="{c}" stroke-width="1.9"/>',
    "mute": '<path d="M4 9.5h3.5L12 5.5v13l-4.5-4H4z" fill="{c}"/><path d="M15.5 9.5l5 5M20.5 9.5l-5 5" stroke="{c}" stroke-width="2" stroke-linecap="round"/>',
    "plus": '<path d="M12 5v14M5 12h14" stroke="{c}" stroke-width="2.6" stroke-linecap="round"/>',
    "minus": '<path d="M5 12h14" stroke="{c}" stroke-width="2.6" stroke-linecap="round"/>',
    "home": '<path d="M4 11.5L12 4.5l8 7V20h-5.5v-5h-5v5H4z" fill="{c}"/>',
    "back": '<path d="M19 12H6M11 6l-6 6 6 6" fill="none" stroke="{c}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>',
    "recents": '<rect x="5" y="5" width="14" height="14" rx="2.5" fill="none" stroke="{c}" stroke-width="2.3"/>',
    "gear": '<path d="M12 8.6a3.4 3.4 0 1 0 0 6.8 3.4 3.4 0 0 0 0-6.8z" fill="none" stroke="{c}" stroke-width="2"/><path d="M12 2.8l1.6 2.6 3-.6.6 3 2.6 1.6-1.4 2.6 1.4 2.6-2.6 1.6-.6 3-3-.6L12 21.2l-1.6-2.6-3 .6-.6-3-2.6-1.6 1.4-2.6-1.4-2.6 2.6-1.6.6-3 3 .6z" fill="none" stroke="{c}" stroke-width="1.6" stroke-linejoin="round"/>',
    "menu": '<path d="M5 7h14M5 12h14M5 17h14" stroke="{c}" stroke-width="2.3" stroke-linecap="round"/>',
    "up": '<path d="M6 15l6-6 6 6" fill="none" stroke="{c}" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>',
    "down": '<path d="M6 9l6 6 6-6" fill="none" stroke="{c}" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>',
    "left": '<path d="M15 6l-6 6 6 6" fill="none" stroke="{c}" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>',
    "right": '<path d="M9 6l6 6-6 6" fill="none" stroke="{c}" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>',
}


def palette(name: str):
    from PySide6.QtGui import QColor, QPalette
    c = THEMES.get(name, THEMES["dark"])
    pal = QPalette()
    roles = {
        QPalette.Window: c["bg"], QPalette.WindowText: c["text"], QPalette.Base: c["input"],
        QPalette.AlternateBase: c["row_alt"], QPalette.Text: c["text"], QPalette.Button: c["btn"],
        QPalette.ButtonText: c["text"], QPalette.Highlight: c["sel"],
        QPalette.HighlightedText: c["text"], QPalette.ToolTipBase: c["panel"],
        QPalette.ToolTipText: c["text"], QPalette.PlaceholderText: c["muted"],
        QPalette.Link: "#7aa7ff" if name == "dark" else "#1e5bd0", QPalette.Mid: c["border"],
        QPalette.Light: c["btn_hover"], QPalette.Midlight: c["btn_hover"], QPalette.Dark: c["border"],
    }
    for role, col in roles.items():
        pal.setColor(role, QColor(col))
    for role in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
        pal.setColor(QPalette.Disabled, role, QColor(c["muted"]))
    return pal


def svg_image(name: str, size=24, color="#ffffff") -> QImage:
    body = SVG[name].replace("{c}", color)
    data = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">{body}</svg>'
    r = QSvgRenderer(QByteArray(data.encode()))
    img = QImage(size, size, QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    r.render(p)
    p.end()
    return img


def icon(name: str, color="#ffffff", size=48) -> QIcon:
    return QIcon(QPixmap.fromImage(svg_image(name, size, color)))


def logo_icon() -> QIcon:
    ic = QIcon()
    for s in (16, 32, 48, 64, 128, 256):
        ic.addPixmap(QPixmap.fromImage(svg_image("logo", s)))
    return ic


ICON_SIZE = QSize(18, 18)


class _RowFitter(QObject):
    """Ajuste la hauteur des lignes d'un tableau pour en afficher ~n à l'écran."""

    def __init__(self, view, n, min_h, max_icon):
        super().__init__(view)
        self.view, self.n, self.min_h, self.max_icon = view, n, min_h, max_icon
        self.last = 0
        view.viewport().installEventFilter(self)

    def eventFilter(self, obj, ev):  # noqa: N802
        if ev.type() == QEvent.Resize:
            self.apply()
        return False

    def apply(self):
        h = max(self.min_h, self.view.viewport().height() // self.n)
        if h != self.last:
            self.last = h
            vh = self.view.verticalHeader()
            vh.setSectionResizeMode(QHeaderView.Fixed)
            vh.setDefaultSectionSize(h)
            ic = max(24, min(self.max_icon, h - 14))
            self.view.setIconSize(QSize(ic, ic))


def fit_rows(view, n=10, min_h=40, max_icon=56):
    view._row_fitter = _RowFitter(view, n, min_h, max_icon)


def resizable_columns(header, key, widths, fixed=()):
    """Colonnes redimensionnables à la souris (comme Nemo), largeurs mémorisées dans la config.

    widths : {colonne: largeur par défaut}. La dernière colonne remplit l'espace restant."""
    from ..config import config
    from PySide6.QtCore import QTimer
    header.setStretchLastSection(True)
    header.setMinimumSectionSize(36)
    saved = config.get(key) or {}
    last = header.count() - 1
    for col, w in widths.items():
        header.setSectionResizeMode(col, QHeaderView.Fixed if col in fixed else QHeaderView.Interactive)
        if col != last:
            header.resizeSection(col, int(saved.get(str(col), w)))
    timer = QTimer(header)
    timer.setSingleShot(True)
    timer.setInterval(600)

    def save():
        config[key] = {str(c): header.sectionSize(c) for c in widths if c != last}
        config.save()
    timer.timeout.connect(save)
    header.sectionResized.connect(lambda *_a: timer.start())
    header._save_timer = timer
