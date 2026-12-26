from __future__ import annotations

import html
import os
from pathlib import Path

from PySide6.QtCore import QByteArray, QSize, Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QApplication, QButtonGroup, QComboBox, QFrame, QMenu, QPushButton, QHBoxLayout, QLabel,
                               QLineEdit, QMainWindow, QMessageBox, QProgressBar, QStackedWidget, QStatusBar,
                               QToolButton, QVBoxLayout, QWidget)

from .. import APP_NAME, AUTHOR, HOMEPAGE, VERSION, adbcore
from ..adbcore import adb
from .. import osutil
from .progress_overlay import ProgressOverlay
from .update_dialog import check_updates
from ..config import CONFIG_DIR, DATA_DIR, config, user_dir
from . import style
from .apps_tab import AppsTab
from .console_tab import ConsoleTab
from .controller import Controller
from .settings_tab import SettingsTab
from .process_tab import ProcessTab
from .store_tab import StoreTab
from .tools_tab import ToolsTab
from ..i18n import _

APK_EXT = (".apk", ".apks", ".xapk", ".apkm")


class Toast(QLabel):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWordWrap(True)
        self.setAlignment(Qt.AlignCenter)
        self.restyle()
        self.hide()
        self.t = QTimer(self)
        self.t.setSingleShot(True)
        self.t.timeout.connect(self.hide)

    def restyle(self):
        c = style.colors()
        self.setStyleSheet("background: %s; color: %s; padding: 12px 18px; border: 1px solid %s;"
                           "border-radius: 12px; font-size: 10pt;" % (c["panel"], c["text"], c["border2"]))

    def show_msg(self, text, ms=5000):
        self.setText(text)
        w = min(560, self.parent().width() - 40)
        self.setFixedWidth(w)
        self.adjustSize()
        self.move((self.parent().width() - w) // 2, self.parent().height() - self.height() - 50)
        self.raise_()
        self.show()
        self.t.start(ms)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("%s %s" % (APP_NAME, VERSION))
        self.setWindowIcon(style.logo_icon())
        self.resize(1280, 800)
        self.setMinimumSize(900, 560)
        self.setAcceptDrops(True)
        self.ctl = Controller()
        from ..config import SUBDIRS
        for sd in SUBDIRS:
            user_dir(sd)

        def _sync_debloat():
            try:
                from ..debloat import sync_lists
                sync_lists()
            except Exception:  # noqa: BLE001 - hors ligne : listes intégrées
                pass
        import threading
        threading.Thread(target=_sync_debloat, daemon=True).start()
        self._build()
        self.apply_theme()
        try:
            g = config.get("window_geometry")
            if g:
                self.restoreGeometry(QByteArray.fromBase64(g.encode()))
        except Exception:
            pass
        self.ctl.status.connect(self.set_status)
        self.ctl.device_changed.connect(self._on_device)
        self.ctl.meta_progress.connect(self.apps.meta_progress)
        self.ctl.meta_started.connect(self._meta_started)
        self.ctl.package_meta.connect(self._meta_item)
        self.ctl.meta_progress.connect(self._meta_progress)
        self.ctl.connecting.connect(self._on_connecting)
        self.ctl.connect_result.connect(self._on_connect_result)
        self.ctl.specs_ready.connect(self._on_specs)
        self.ram_timer = QTimer(self)
        self.ram_timer.timeout.connect(self.ctl.refresh_ram)
        self.ram_timer.start(10000)
        QTimer.singleShot(50, self.ctl.start)
        if config.get("update_check", True) and not os.environ.get("ADBPILOT_NO_UPDATE"):
            QTimer.singleShot(6000, lambda: check_updates(self))

    # -- construction ------------------------------------------------------
    def _hdr_btn(self, name, tip, fn):
        b = QToolButton()
        b.setObjectName("hdr")
        b.setToolTip(tip)
        b.setIconSize(QSize(19, 19))
        b.setProperty("svg", name)
        b.clicked.connect(fn)
        self._hdr_buttons.append(b)
        return b

    NAV = [("nav_apps", "Applications"), ("nav_store", "Store"), ("nav_tools", None), ("nav_proc", None),
           ("nav_console", "Console"), ("nav_settings", None), ("nav_about", None)]

    def _build(self):
        self._hdr_buttons = []
        self._svg_buttons = []  # (bouton, icône, couleur : "muted" | "text" | couleur fixe)
        central = QWidget()
        central.setObjectName("central")
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ---- barre latérale ----
        side = QFrame()
        side.setObjectName("sidebar")
        side.setFixedWidth(236)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(12, 16, 12, 12)
        sl.setSpacing(3)
        brand = QHBoxLayout()
        brand.setContentsMargins(6, 0, 4, 14)
        brand.setSpacing(8)
        logo = QLabel()
        logo.setPixmap(style.logo_icon().pixmap(QSize(32, 32)))
        brand.addWidget(logo)
        la = QLabel("ADB")
        la.setObjectName("logoA")
        lb = QLabel("Pilot")
        lb.setObjectName("logoB")
        nm = QHBoxLayout()
        nm.setSpacing(0)
        nm.addWidget(la)
        nm.addWidget(lb)
        brand.addLayout(nm)
        brand.addStretch(1)
        ver = QLabel(VERSION)
        ver.setObjectName("verBadge")
        brand.addWidget(ver)
        sl.addLayout(brand)

        self.tabs = QStackedWidget()
        self._pages = []
        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        self.nav_buttons = []
        self.nav_count = None
        for i, (ic, label) in enumerate(self.NAV):
            b = QPushButton()
            b.setObjectName("nav")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setIconSize(QSize(18, 18))
            b.setProperty("navIndex", i)
            self._svg_buttons.append((b, ic, "nav"))
            self.nav_group.addButton(b, i)
            if i == 0:
                bl = QHBoxLayout(b)
                bl.setContentsMargins(0, 0, 12, 0)
                bl.addStretch(1)
                self.nav_count = QLabel("")
                self.nav_count.setObjectName("navCount")
                self.nav_count.setAttribute(Qt.WA_TransparentForMouseEvents)
                bl.addWidget(self.nav_count)
            sl.addWidget(b)
            self.nav_buttons.append(b)
        self.nav_group.idClicked.connect(self.tabs.setCurrentIndex)
        sl.addStretch(1)

        # carte de l'appareil connecté
        card = QFrame()
        card.setObjectName("devCard")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(14, 12, 14, 12)
        cl.setSpacing(6)
        st = QHBoxLayout()
        st.setSpacing(7)
        self.dev_dot = QLabel()
        self.dev_dot.setFixedSize(8, 8)
        st.addWidget(self.dev_dot)
        self.dev_state = QLabel()
        self.dev_state.setObjectName("devState")
        st.addWidget(self.dev_state, 1)
        cl.addLayout(st)
        self.dev_label = QLabel(_("Aucun appareil connecté"))
        self.dev_label.setObjectName("deviceNameOff")
        self.dev_label.setWordWrap(True)
        cl.addWidget(self.dev_label)
        self.dev_model = QLabel()
        self.dev_model.setObjectName("devModel")
        self.dev_model.setWordWrap(True)
        cl.addWidget(self.dev_model)
        self.dev_addr = QLabel()
        self.dev_addr.setObjectName("devAddr")
        self.dev_addr.setTextInteractionFlags(Qt.TextSelectableByMouse)
        cl.addWidget(self.dev_addr)
        self.ram_box = QWidget()
        rl = QVBoxLayout(self.ram_box)
        rl.setContentsMargins(0, 4, 0, 0)
        rl.setSpacing(4)
        rh = QHBoxLayout()
        r1 = QLabel("RAM")
        r1.setObjectName("ramLbl")
        rh.addWidget(r1)
        rh.addStretch(1)
        self.lbl_ram = QLabel(_("– / – Mo"))
        self.lbl_ram.setObjectName("ramVal")
        rh.addWidget(self.lbl_ram)
        rl.addLayout(rh)
        self.bar_ram = QProgressBar()
        self.bar_ram.setTextVisible(False)
        self.bar_ram.setFixedHeight(6)
        rl.addWidget(self.bar_ram)
        cl.addWidget(self.ram_box)
        btns = QHBoxLayout()
        btns.setSpacing(6)
        btns.setContentsMargins(0, 4, 0, 0)
        self.b_info = QPushButton(_("Infos"))
        self.b_info.setObjectName("cardMini")
        self.b_info.setEnabled(False)
        self.b_info.clicked.connect(self._show_specs)
        self._specs_text = ""
        btns.addWidget(self.b_info, 1)
        self.b_screen = QPushButton(_("Écran"))
        self.b_screen.setObjectName("cardMini")
        self.b_screen.setToolTip(_("Contrôler l'écran de l'appareil (scrcpy)"))
        self.b_screen.clicked.connect(lambda: self.tools_tab.launch_scrcpy())
        btns.addWidget(self.b_screen, 1)
        self.b_tcpip = QPushButton(_("Wi-Fi"))
        self.b_tcpip.setObjectName("cardMini")
        self.b_tcpip.setToolTip(_("Active le débogage ADB en Wi-Fi sur l'appareil branché en USB "
                                "(adb tcpip) puis s'y connecte"))
        self.b_tcpip.clicked.connect(lambda: self.tools_tab.to_wifi())
        btns.addWidget(self.b_tcpip, 1)
        self.b_off = QPushButton()
        self.b_off.setObjectName("cardMini")
        self.b_off.setFixedWidth(30)
        self.b_off.setToolTip(_("Déconnecter l'appareil réseau"))
        self._svg_buttons.append((self.b_off, "power", "#f87171"))
        self.b_off.clicked.connect(lambda: self.ctl.current and self.ctl.disconnect_ip(self.ctl.current.serial))
        btns.addWidget(self.b_off)
        cl.addLayout(btns)
        sl.addWidget(card)
        root.addWidget(side)

        # ---- contenu ----
        content = QWidget()
        col = QVBoxLayout(content)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(0)
        top = QFrame()
        top.setObjectName("topbar")
        top.setFixedHeight(64)
        tl = QHBoxLayout(top)
        tl.setContentsMargins(16, 0, 18, 0)
        tl.setSpacing(8)
        self.header = top
        tl.addWidget(self._hdr_btn("refresh", _("Rafraîchir"), self._refresh_all))
        tl.addWidget(self._hdr_btn("folder", _("Ouvrir le dossier ADB_Pilot (%s)") % user_dir(),
                                   lambda: self._open_dir(str(user_dir()))))
        tl.addSpacing(4)
        self.search = QLineEdit()
        self.search.setObjectName("search")
        self.search.setPlaceholderText(_("Rechercher une appli ou un paquet…"))
        self.search.setClearButtonEnabled(True)
        self.search.setMinimumWidth(300)
        self.search.setMaximumWidth(420)
        self.search_action = self.search.addAction(style.icon("search", "#8b93a3"), QLineEdit.LeadingPosition)
        self.search.textChanged.connect(lambda t: (self.apps.set_search(t), self.store_tab.set_search(t)))
        tl.addWidget(self.search, 1)
        tl.addStretch(1)
        grp = QFrame()
        grp.setObjectName("connGroup")
        grp.setFixedHeight(38)
        gl = QHBoxLayout(grp)
        gl.setContentsMargins(0, 0, 0, 0)
        gl.setSpacing(0)
        self.ip = QLineEdit()
        self.ip.setFixedWidth(150)
        self.ip.setPlaceholderText(_("IP de l'appareil"))
        self.ip.setText(config.get("last_ip", ""))
        self.ip.returnPressed.connect(self._connect_clicked)
        self.ip.textChanged.connect(lambda _t: self._update_go())
        gl.addWidget(self.ip)
        self.port = QComboBox()
        self.port.setEditable(True)
        self.port.addItems(["Auto", "5555", "5556", "5037"])
        self.port.setFixedWidth(86)
        self.port.setToolTip(_("Port ADB (Auto = 5555)"))
        pv = str(config.get("port", "auto"))
        self.port.setCurrentText("Auto" if pv.lower() == "auto" else pv)
        self.port.currentTextChanged.connect(self._port_changed)
        gl.addWidget(self.port)
        sep = QFrame()
        sep.setObjectName("connSep")
        sep.setFixedWidth(1)
        gl.addWidget(sep)
        self.b_hist = QToolButton()
        self.b_hist.setObjectName("hdr")
        self.b_hist.setToolTip(_("Historique des connexions"))
        self.b_hist.setIconSize(QSize(18, 18))
        self.b_hist.setProperty("svg", "history")
        self.b_hist.setPopupMode(QToolButton.InstantPopup)
        self.hist_menu = QMenu(self)
        self.hist_menu.aboutToShow.connect(self._fill_history)
        self.b_hist.setMenu(self.hist_menu)
        self._hdr_buttons.append(self.b_hist)
        gl.addWidget(self.b_hist)
        tl.addWidget(grp)
        self.b_theme = QToolButton()
        self.b_theme.setObjectName("hdr")
        self.b_theme.setIconSize(QSize(19, 19))
        self.b_theme.setCursor(Qt.PointingHandCursor)
        self.b_theme.clicked.connect(self._toggle_theme)
        tl.addWidget(self.b_theme)
        self.b_scan = QPushButton(_("Détecter"))
        self.b_scan.setObjectName("scanBtn")
        self._svg_buttons.append((self.b_scan, "detect", "text"))
        self.b_scan.setToolTip(_("Rechercher les appareils Android sur le réseau local"))
        self.b_scan.clicked.connect(self._open_scan)
        tl.addWidget(self.b_scan)
        self.b_go = QPushButton(_("Connecter"))
        self.b_go.setObjectName("goBtn")
        self.b_go.setToolTip(_("Se connecter en Wi-Fi à l'IP saisie"))
        self.b_go.setMinimumWidth(130)
        self.b_go.clicked.connect(self._connect_clicked)
        tl.addWidget(self.b_go)
        col.addWidget(top)

        self.apps = AppsTab(self.ctl, self)
        self.tools_tab = ToolsTab(self.ctl, self)
        self.store_tab = StoreTab(self.ctl, self)
        self.procs = ProcessTab(self.ctl, self)
        self.console = ConsoleTab(self.ctl, self)
        self.settings = SettingsTab(self.ctl, self)
        pages = [self.apps, self.store_tab, self.tools_tab, self.procs, self.console, self.settings, self._about()]
        names = ["Applications", "Store", _("Outils"), _("Processus"), "Console", _("Paramètres"), _("À propos")]
        self._pages = pages
        for i, (w, n) in enumerate(zip(pages, names)):
            self.tabs.addWidget(self._page(w) if w is not self.apps else w)
            self.nav_buttons[i].setText("  " + n)
        self.nav_buttons[0].setChecked(True)
        self.tabs.currentChanged.connect(self._tab_shown)
        col.addWidget(self.tabs, 1)
        root.addWidget(content, 1)

        sb = QStatusBar()
        sb.setSizeGripEnabled(False)
        self.status_dot = QLabel()
        self.status_dot.setFixedSize(7, 7)
        self.status_dot.setStyleSheet("background:#22c55e; border-radius:3px;")
        sb.addWidget(self.status_dot)
        self.status_lbl = QLabel(_("Prêt"))
        sb.addWidget(self.status_lbl, 1)
        self.setStatusBar(sb)
        self.toast_w = Toast(self)
        self.overlay = ProgressOverlay(central, top)
        self.ctl.ram_ready.connect(self._on_ram)
        self.ctl.info_ready.connect(self._on_info)
        self._dev_info = {}
        self._dev_info_serial = None
        self._on_device(None)

    def _page(self, w):
        """Marges uniformes autour d'un onglet (l'onglet Applications gère les siennes)."""
        box = QWidget()
        lay = QVBoxLayout(box)
        lay.setContentsMargins(18, 16, 18, 12)
        lay.addWidget(w)
        return box

    def _tab_shown(self, i):
        w = self._pages[i] if 0 <= i < len(self._pages) else None
        self.search.setVisible(w in (self.apps, self.store_tab))
        b = self.nav_group.button(i)
        if b is not None and not b.isChecked():
            b.setChecked(True)

    def set_current_tab(self, w):
        if w in self._pages:
            self.tabs.setCurrentIndex(self._pages.index(w))

    def current_tab(self):
        i = self.tabs.currentIndex()
        return self._pages[i] if 0 <= i < len(self._pages) else None

    def set_app_count(self, n):
        if self.nav_count is not None:
            self.nav_count.setText(str(n) if n else "")

    def _on_ram(self, used, total):
        self.lbl_ram.setText(_("%d / %d Mo") % (used, total))
        self.bar_ram.setMaximum(max(total, 1))
        self.bar_ram.setValue(used)

    def _on_info(self, info):
        self._dev_info = dict(info or {})
        self._dev_info_serial = self.ctl.current.serial if self.ctl.current else None
        self._on_device(self.ctl.current)

    def _update_go(self):
        cur = self.ctl.current
        text = self.ip.text().strip()
        disc = bool(cur and cur.is_network and (not text or cur.serial.split(":")[0] == text.split(":")[0]))
        self.b_go.setText(_("Déconnecter") if disc else _("Connecter"))
        if self.b_go.property("disconnect") != disc:
            self.b_go.setProperty("disconnect", disc)
            self.b_go.style().unpolish(self.b_go)
            self.b_go.style().polish(self.b_go)

    # -- fenêtre de progression (lecture des noms / icônes) -------------------
    META_OVERLAY_MIN = 5  # en dessous, simple barre discrète

    def _meta_started(self, total):
        self._meta_overlay = total >= self.META_OVERLAY_MIN
        if self._meta_overlay:
            dev = self.ctl.current.label if self.ctl.current else ""
            self.overlay.start(_("Lecture des noms et icônes"),
                               _("%s · lecture directe dans les APK") % dev, total, on_cancel=self.ctl.cancel_meta)

    def _meta_item(self, p):
        if getattr(self, "_meta_overlay", False) and self.overlay.isVisible():
            state = "ok" if (p.label or p.icon is not None) else ("skip" if p.meta_done else "err")
            self.overlay.item(p.name, p.display, p.icon, state)

    def _meta_progress(self, n, total):
        if getattr(self, "_meta_overlay", False) and self.overlay.isVisible():
            self.overlay.set_done(n)
            if n >= total:
                self._meta_overlay = False
                self.overlay.finish(_("Noms et icônes à jour"))

    def _open_scan(self):
        from .scan_popup import ScanPopup
        if getattr(self, "_scan", None) is None:
            self._scan = ScanPopup(self)
        self._scan.open_below(self.b_scan)

    def connect_to(self, ip, port):
        """Connexion depuis la détection réseau : remplit l'IP (et le port) puis lance la connexion."""
        target = ip if str(port) in ("", "5555") else "%s:%s" % (ip, port)
        self.ip.setText(target)
        self.ctl.connect_ip(target)

    def _about(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(30, 24, 30, 24)
        lbl = QLabel(
            _("<h2>%s %s</h2>"
            "<p style='font-size:12pt'>Développé par <b>%s</b><br>"
            "<a href='%s'>%s</a></p>"
            "<p>Gestionnaire d'appareils Android via ADB pour Linux, Windows et macOS, natif (Python + Qt6).</p>"
            "<ul><li>Liste des applications avec noms, icônes et versions, filtres, recherche</li>"
            "<li>Désactiver / activer / désinstaller (utilisateur 0) / restaurer, forcer l'arrêt, "
            "effacer les données ou le cache, sauvegarder les fichiers d'installation</li>"
            "<li>Bibliothèque d'APK : APK / split APK / XAPK / APKS / APKM (glisser-déposer)</li>"
            "<li>Assistant debloat (listes debloat0-3, protection automatique des téléphones), presets, permissions</li>"
            "<li>Gestionnaire de processus, console adb / fastboot, shell, logcat</li>"
            "<li>Captures, vidéo, touches, scrcpy (enregistrement), Wi-Fi / appairage</li></ul>"
            "<p><b>Dossiers</b> : %s<br>"
            "&nbsp;&nbsp;images · videos · install · apps · store</p>"
            "<p>Composants tiers : Qt 6 / PySide6 (LGPL-3.0), "
            "<a href='https://github.com/Genymobile/scrcpy'>scrcpy</a> (Apache-2.0), descriptions "
            "<a href='https://github.com/Universal-Debloater-Alliance/universal-android-debloater-next-generation'>UAD-ng</a> "
            "(GPL-3.0).</p>"
            "<p>Licence : GPL-3.0. Projet indépendant, sans lien avec ADB AppControl.</p>"
            "<p style='color:#888'>Configuration : %s<br>Outils téléchargés : %s</p>")
            % (APP_NAME, VERSION, AUTHOR, HOMEPAGE, HOMEPAGE, html.escape(str(user_dir())),
               html.escape(str(CONFIG_DIR)), html.escape(str(DATA_DIR))))
        lbl.setOpenExternalLinks(True)
        lbl.setWordWrap(True)
        lbl.setTextInteractionFlags(Qt.TextBrowserInteraction)
        lay.addWidget(lbl)
        if osutil.MACOS:
            warn = QLabel(_("⚠ Version macOS en bêta : pas encore testée sur un vrai Mac. "
                            "Merci de signaler tout problème sur GitHub."))
            warn.setWordWrap(True)
            warn.setStyleSheet("color:#ffb84d; font-weight:600;")
            lay.addWidget(warn)
        if osutil.WINDOWS and osutil.machine() == "arm64":
            warn = QLabel(_("⚠ Version Windows ARM64 (Snapdragon…) : pas encore testée sur un vrai appareil ARM. "
                            "Merci de signaler tout problème sur GitHub."))
            warn.setWordWrap(True)
            warn.setStyleSheet("color:#ffb84d; font-weight:600;")
            lay.addWidget(warn)
        lay.addStretch(1)
        return w

    def apply_theme(self):
        name = config.get("theme", "dark")
        app = QApplication.instance()
        style.load_fonts()
        app.setPalette(style.palette(name))
        app.setStyleSheet(style.qss(name))
        c = style.colors()
        for b in self._hdr_buttons:
            b.setIcon(style.icon(b.property("svg"), c["muted"]))
        for b, ic, col in self._svg_buttons:
            if col == "nav":
                b.setIcon(self._nav_icon(ic))
            else:
                b.setIcon(style.icon(ic, c.get(col, col)))
        self.search_action.setIcon(style.icon("search", c["muted"]))
        dark = style.is_dark()
        self.b_theme.setIcon(style.icon("sun" if dark else "moon", "#fbbf24" if dark else c["muted"]))
        self.b_theme.setToolTip(_("Passer au thème clair") if dark else _("Passer au thème sombre"))
        if hasattr(self, "settings") and hasattr(self.settings, "sync_theme"):
            self.settings.sync_theme()
        self.toast_w.restyle()
        for t in (getattr(self, "apps", None), getattr(self, "_scan", None)):
            if t is not None and hasattr(t, "restyle"):
                t.restyle()
        self._on_device(self.ctl.current)

    def _toggle_theme(self):
        config["theme"] = "blue" if style.is_dark() else "dark"
        config.save()
        self.apply_theme()

    def _nav_icon(self, name):
        from PySide6.QtGui import QIcon, QPixmap
        c = style.colors()
        ic = QIcon()
        ic.addPixmap(QPixmap.fromImage(style.svg_image(name, 36, c["muted"])), QIcon.Normal, QIcon.Off)
        ic.addPixmap(QPixmap.fromImage(style.svg_image(name, 36, c["text"])), QIcon.Normal, QIcon.On)
        return ic

    # -- statut / messages -------------------------------------------------
    def set_status(self, text):
        self.status_lbl.setText(text.replace("\n", " — "))

    def notify(self, title, body):
        """Toast dans la fenêtre + notification du bureau (notify-send)."""
        self.toast("%s\n%s" % (title, body), 8000)
        osutil.desktop_notify(title, body)

    def toast(self, text, ms=6000):
        self.toast_w.show_msg(text, ms)
        self.set_status(text)

    # -- appareils ---------------------------------------------------------
    def _on_device(self, dev):
        c = style.colors()
        info = self._dev_info if (dev and self._dev_info_serial == dev.serial) else {}
        if dev is None:
            self.dev_label.setText(_("Aucun appareil connecté"))
            self.dev_label.setObjectName("deviceNameOff")
            self.dev_state.setText(_("HORS LIGNE"))
            self.dev_model.setText(_("Branche un appareil en USB ou saisis son IP en haut."))
            self.dev_addr.setText("")
            dot = c["muted"]
            self.set_status(_("En attente d'un appareil (USB ou Wi-Fi)…"))
        elif dev.state == "device":
            name = info.get("device_name") or dev.label
            model = dev.label if name != dev.label else ""
            rel = info.get("release")
            self.dev_label.setText(name)
            self.dev_label.setObjectName("deviceName")
            self.dev_state.setText(" · ".join([_("CONNECTÉ"), _("WI-FI") if dev.is_network else "USB"]))
            self.dev_model.setText(" · ".join(x for x in (model, ("Android %s" % rel) if rel else "") if x))
            self.dev_addr.setText(dev.serial)
            dot = c["ok"]
        else:
            self.dev_label.setText(dev.serial)
            self.dev_label.setObjectName("deviceNameOff")
            self.dev_state.setText(dev.state.upper())
            self.dev_model.setText(_("Accepte la demande de débogage sur l'écran de l'appareil.")
                                   if "unauthorized" in dev.state else "")
            self.dev_addr.setText("")
            dot = "#f59e0b"
        self.dev_model.setVisible(bool(self.dev_model.text()))
        self.dev_addr.setVisible(bool(self.dev_addr.text()))
        self.dev_dot.setStyleSheet("background:%s; border-radius:4px;" % dot)
        self.dev_label.style().unpolish(self.dev_label)
        self.dev_label.style().polish(self.dev_label)
        ready = bool(dev and dev.state == "device")
        net = bool(dev and dev.is_network)
        self.ram_box.setVisible(ready)
        self.b_screen.setEnabled(ready)
        self.b_tcpip.setVisible(ready and not net)
        self.b_off.setVisible(net)
        self.b_go.setToolTip(_("Déconnecter %s (re-cliquer)") % dev.serial if net
                             else _("Se connecter en Wi-Fi à l'IP saisie"))
        self._update_go()
        if not ready:
            self._specs_text = ""
            self.b_info.setText(_("Infos"))
            self.b_info.setEnabled(False)
            self.lbl_ram.setText(_("– / – Mo"))
            self.bar_ram.setValue(0)

    def _port_changed(self, t):
        t = t.strip()
        config["port"] = "auto" if (not t or t.lower() == "auto") else t
        config.save()

    def _fill_history(self):
        m = self.hist_menu
        m.clear()
        hist = config.get("ip_history", [])
        names = config.get("ip_names", {})
        if not hist:
            a = m.addAction(_("(historique vide)"))
            a.setEnabled(False)
        for h in hist:
            name = names.get(h.split(":")[0])
            label = "%s  —  %s" % (name, h) if name else h
            m.addAction(style.icon("wifi", style.colors()["accent"]), label,
                        lambda h=h: (self.ip.setText(h), self.ctl.connect_ip(h)))
        m.addSeparator()
        m.addAction(_("Déconnecter tous les appareils réseau"), lambda: self.ctl.disconnect_ip())
        if hist:
            m.addAction(_("Effacer l'historique"), self._clear_history)

    def _clear_history(self):
        config["ip_history"] = []
        config.save()

    def _on_connecting(self, target):
        self.b_go.setEnabled(False)
        self.toast(_("Connexion à %s…") % target, 15000)

    def _on_connect_result(self, target, ok, text):
        self.b_go.setEnabled(True)
        if ok:
            self.toast(_("Connecté à %s") % target, 3000)
            return
        low = (text or "").lower()
        if "authenticate" in low or "unauthorized" in low:
            hint = _("Accepte la demande de débogage qui s'affiche sur l'écran de l'appareil.")
        elif "refused" in low:
            hint = (_("L'appareil refuse la connexion : le débogage ADB réseau n'est pas activé "
                    "(Options développeur → Débogage ADB / ADB sans fil), ou le port n'est pas 5555."))
        elif "délai" in low or "timed out" in low or "no route" in low or "unreachable" in low or not low:
            hint = (_("Pas de réponse : vérifie l'IP, que l'appareil est allumé sur le même réseau, "
                    "et que le débogage ADB réseau est activé."))
        else:
            hint = text
        self.toast(_("Échec de la connexion à %s\n%s") % (target, hint), 10000)

    def _on_specs(self, sp):
        parts = []
        if sp.get("ram_gb"):
            parts.append(_("RAM %s Go") % sp["ram_gb"])
        if sp.get("storage_gb"):
            parts.append(_("Stockage %s GB") % sp["storage_gb"])
        if sp.get("android"):
            parts.append(_("Android %s") % sp["android"])
        warn = sp.get("fake") or sp.get("ram_fake")
        summary = " · ".join(parts)
        tip = [_("RAM détectée : %s") % sp.get("ram_exact", "?"),
               _("Stockage /data : %s") % sp.get("storage_exact", "?"),
               _("Android réel : %s (API %s) — lu dans framework-res.apk") % (sp.get("android", "?"), sp.get("sdk", "?")),
               _("build.prop annonce : Android %s (API %s)") % (sp.get("claimed", "?"), sp.get("claimed_sdk", "?"))]
        if sp.get("fake"):
            tip.append(_("⚠ build.prop semble modifié : la version annoncée ne correspond pas au système réel."))
        if sp.get("ram_fake"):
            tip.append(_("⚠ RAM truquée par la ROM : elle annonce %s Go, l'appareil n'en a que %s Go.")
                       % (sp["ram_fake"], sp.get("ram_gb", "?")))
        self._specs_text = summary + "\n\n" + "\n".join(tip)
        self.b_info.setText(_("Infos") + ("  ⚠" if warn else ""))
        self.b_info.setToolTip(summary)
        self.b_info.setEnabled(True)

    def _show_specs(self):
        if self._specs_text:
            self.toast_w.show_msg(self._specs_text, 12000)

    def _connect_clicked(self):
        text = self.ip.text().strip()
        cur = self.ctl.current
        host = text.split(":")[0]
        if cur and cur.is_network and (not text or cur.serial.split(":")[0] == host):
            self.ctl.disconnect_ip(cur.serial)
            return
        if not text:
            self.toast(_("Saisis l'adresse IP de l'appareil (débogage ADB réseau activé)."))
            return
        self.ctl.connect_ip(text)

    def _refresh_all(self):
        self.ctl.poll_devices()
        if self.ctl.ready:
            self.ctl.load_info()
            self.ctl.refresh_packages()
            self.ctl.refresh_ram()

    # -- installation ------------------------------------------------------
    def install_dialog(self):
        self.set_current_tab(self.apps)
        self.apps.show_installer()

    def install_files(self, files):
        if not self.ctl.ready:
            self.toast(_("Aucun appareil connecté."))
            return
        apks = [f for f in files if f.lower().endswith(".apk")]
        bundles = [f for f in files if f.lower().endswith((".apks", ".xapk", ".apkm"))]
        split = False
        if len(apks) > 1:
            r = QMessageBox.question(
                self, _("Plusieurs APK"),
                _("Ces %d APK forment-ils une seule application (split APK : base + config) ?\n\n"
                "Oui = installation groupée (install-multiple)\nNon = chaque APK séparément") % len(apks))
            split = r == QMessageBox.Yes
        self.toast(_("Installation de %d fichier(s)…") % (len(apks) + len(bundles)), 3000)

        def work():
            ok = 0
            jobs = ([apks] if split else [[a] for a in apks]) + [[b] for b in bundles]
            for job in jobs:
                names = ", ".join(Path(x).name for x in job)
                self.ctl.log.emit(_(">> Installation : %s") % html.escape(names), "cmd")
                if job[0].lower().endswith(APK_EXT[1:]):
                    r = adbcore.install_bundle(job[0], log=lambda s: self.ctl.log.emit(s, "info"))
                else:
                    r = adbcore.install_apks(job)
                if r.ok and "Failure" not in r.out:
                    ok += 1
                    self.ctl.log.emit(_("[Succès] : %s installé") % html.escape(names), "ok")
                else:
                    self.ctl.log.emit(_("[Erreur] : %s") % html.escape(r.text), "err")
            return ok, len(jobs)

        def done(res):
            if isinstance(res, Exception):
                return
            ok, n = res
            self.toast(_("Installation : %d/%d réussie(s)%s") % (
                ok, n, "" if ok == n else _(" — détails dans la Console")))
            self.ctl.refresh_packages()
        self.ctl.submit(work, done=done)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() and any(u.toLocalFile().lower().endswith(APK_EXT)
                                          for u in e.mimeData().urls()):
            e.acceptProposedAction()

    def dropEvent(self, e):
        files = [u.toLocalFile() for u in e.mimeData().urls() if u.toLocalFile().lower().endswith(APK_EXT)]
        if not files:
            return
        if self.current_tab() is self.apps and self.apps.installer_visible():
            self.apps.installer.add_files(files)
        else:
            self.install_files(files)

    # -- divers ------------------------------------------------------------
    def open_terminal_shell(self):
        if not self.ctl.ready:
            self.toast(_("Aucun appareil connecté."))
            return
        exe = adbcore.find_adb()
        cmd = [exe, "-s", adb.serial, "shell"]
        title = _("adb shell — %s") % (self.ctl.current.label)
        term = osutil.open_terminal(cmd, title, str(user_dir()))
        if term:
            self.ctl.log.emit(">> %s %s" % (term, " ".join(cmd)), "cmd")
            return
        self.toast(_("Aucun terminal trouvé. Utilise le bouton Shell de la console."))

    def _open_dir(self, d):
        if d:
            Path(d).mkdir(parents=True, exist_ok=True)
            QDesktopServices.openUrl(QUrl.fromLocalFile(d))

    def restart(self):
        import os
        import sys
        from PySide6.QtCore import QProcess
        self.close()
        args = sys.argv[1:] if getattr(sys, "frozen", False) else ["-m", "adbpilot"] + sys.argv[1:]
        QProcess.startDetached(sys.executable, args, os.getcwd())
        QApplication.instance().quit()

    def closeEvent(self, e):
        config["window_geometry"] = bytes(self.saveGeometry().toBase64()).decode()
        config.save()
        self.ram_timer.stop()
        self.procs.timer.stop()
        self.console.shutdown()
        self.ctl.shutdown()
        super().closeEvent(e)
