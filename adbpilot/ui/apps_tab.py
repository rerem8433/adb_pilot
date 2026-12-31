from __future__ import annotations

import html
import json
import re
from pathlib import Path

from PySide6.QtCore import (QAbstractTableModel, QEvent, QModelIndex, QPoint, QRectF, QSize, QSortFilterProxyModel, Qt,
                            Signal)
from PySide6.QtGui import QAction, QBrush, QColor, QFont, QFontMetrics, QGuiApplication, QIcon, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import (QAbstractItemView, QButtonGroup, QCheckBox, QFileDialog, QFrame,
                               QHBoxLayout, QHeaderView, QLabel, QMenu, QMessageBox,
                               QProgressBar, QPushButton, QStackedWidget, QStyle, QStyledItemDelegate, QTableView,
                               QToolButton, QVBoxLayout, QWidget)

from .. import adbcore, debloat
from ..adbcore import Package
from ..config import PRESETS_DIR, config
from . import style
from .dialogs import AppInfoDialog, DebloatWizard, PermissionsDialog
from ..i18n import _

COL_CHECK, COL_NAME, COL_VERSION, COL_SIZE, COL_MORE = range(5)
COL_PKG = COL_NAME  # le paquet s'affiche sous le nom
HEADERS = ["", _("Application"), "Version", _("Taille"), ""]
ROW_H = 54


def fmt_size(n):
    if not n:
        return ""
    return ("%.2f" % (n / 1048576)).replace(".", ",") + " " + _("Mo")


class AppModel(QAbstractTableModel):
    checked_changed = Signal()

    def __init__(self):
        super().__init__()
        self.pkgs: list[Package] = []
        self.index_of: dict[str, int] = {}
        self.checked: set[str] = set()
        self._placeholder = None
        self._icon_cache: dict[int, QIcon] = {}

    def placeholder(self):
        if self._placeholder is None:
            self._placeholder = style.icon("app", "#3ddc84", 64)
        return self._placeholder

    def set_packages(self, pkgs):
        self.beginResetModel()
        self.pkgs = list(pkgs)
        self.index_of = {p.name: i for i, p in enumerate(self.pkgs)}
        names = set(self.index_of)
        self.checked &= names
        self._icon_cache.clear()
        self.endResetModel()
        self.checked_changed.emit()

    def update_package(self, p: Package):
        i = self.index_of.get(p.name)
        if i is None:
            return
        self.pkgs[i] = p
        self._icon_cache.pop(id(p), None)
        self.dataChanged.emit(self.index(i, 0), self.index(i, len(HEADERS) - 1))

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.pkgs)

    def columnCount(self, parent=QModelIndex()):
        return len(HEADERS)

    def headerData(self, s, o, role=Qt.DisplayRole):
        if o == Qt.Horizontal and role == Qt.DisplayRole:
            return HEADERS[s].upper()
        if o == Qt.Horizontal and role == Qt.TextAlignmentRole and s == COL_SIZE:
            return int(Qt.AlignRight | Qt.AlignVCenter)
        return None

    def flags(self, idx):
        f = Qt.ItemIsEnabled | Qt.ItemIsSelectable
        if idx.column() == COL_CHECK:
            f |= Qt.ItemIsUserCheckable
        return f

    def data(self, idx, role=Qt.DisplayRole):
        p = self.pkgs[idx.row()]
        c = idx.column()
        if role == Qt.UserRole:
            return p
        if c == COL_CHECK and role == Qt.CheckStateRole:
            return Qt.Checked if p.name in self.checked else Qt.Unchecked
        if role == Qt.DisplayRole:
            if c == COL_NAME:
                return p.display
            if c == COL_SIZE:
                return fmt_size(p.size)
            if c == COL_VERSION:
                return p.version or ""
        if role == Qt.ToolTipRole and c == COL_SIZE:
            d = (fmt_size(p.data_size) or "0 " + _("Mo")) if p.data_size is not None else _("inconnues")
            return _("APK : %s\nDonnées + cache : %s") % (fmt_size(p.apk_size) or "?", d)
        if role == Qt.UserRole + 1:  # tri
            if c == COL_NAME:
                return p.display.lower()
            if c == COL_SIZE:
                return p.size
            if c == COL_VERSION:
                return ".".join("%09d" % (int(x) if x.isdigit() else 0)
                                for x in (re.split(r"[.\-_ ]", p.version or "") + ["0"] * 6)[:6])
            if c == COL_CHECK:
                return 0 if p.name in self.checked else 1
            return p.name
        if role == Qt.DecorationRole and c == COL_NAME:
            ic = self._icon_cache.get(id(p))
            if ic is None:
                ic = QIcon(QPixmap.fromImage(p.icon)) if p.icon is not None else self.placeholder()
                self._icon_cache[id(p)] = ic
            return ic
        if role == Qt.BackgroundRole and p.name in self.checked:
            col = QColor(style.colors()["accent"])
            col.setAlpha(46)
            return QBrush(col)
        if role == Qt.ForegroundRole:
            if p.deleted:
                return QBrush(QColor("#ff5c5c"))
            if p.disabled:
                return QBrush(QColor("#8a8a8e"))
            if c in (COL_SIZE, COL_VERSION):
                return QBrush(QColor(style.colors()["pill_text"]))
        if role == Qt.FontRole and c == COL_NAME:
            f = QFont()
            f.setPointSizeF(10.5)
            f.setWeight(QFont.Medium)
            if p.disabled or p.deleted:
                f.setItalic(True)
            return f
        if role == Qt.TextAlignmentRole and c == COL_SIZE:
            return int(Qt.AlignRight | Qt.AlignVCenter)
        if role == Qt.ToolTipRole and c == COL_MORE:
            return _("Actions")
        if role == Qt.ToolTipRole:
            lines = ["<b>%s</b><br>%s" % (html.escape(p.display), html.escape(p.name))]
            if p.version:
                lines.append(_("Version : %s") % html.escape(p.version))
            state = _("supprimée (utilisateur 0)") if p.deleted else (_("désactivée") if p.disabled else "active")
            lines.append("%s · %s" % (_("Système") if p.system else _("Utilisateur"), state))
            lines.append(html.escape(p.path))
            lv = next((i for i in range(4) if debloat.matches_level(p.name, i)), None)
            if lv is not None:
                lines.append(_("<hr><b>Liste debloat : %s</b> (debloat%d.db)") % (debloat.LEVELS[lv][0], lv))
            d = debloat.info(p.name)
            if d and d.get("description"):
                lines.append(_("<span style='color:#aaa'>%s</span>") % html.escape(
                    d["description"].strip().splitlines()[0][:160]))
            return "<br>".join(lines)
        return None

    def setData(self, idx, value, role=Qt.EditRole):
        if idx.column() == COL_CHECK and role == Qt.CheckStateRole:
            p = self.pkgs[idx.row()]
            if Qt.CheckState(value) == Qt.Checked:
                self.checked.add(p.name)
            else:
                self.checked.discard(p.name)
            self.dataChanged.emit(self.index(idx.row(), 0), self.index(idx.row(), len(HEADERS) - 1))
            self.checked_changed.emit()
            return True
        return False

    def set_checked(self, names, on=True):
        names = set(names) & set(self.index_of)
        if on:
            self.checked |= names
        else:
            self.checked -= names
        if self.pkgs:
            self.dataChanged.emit(self.index(0, 0), self.index(len(self.pkgs) - 1, len(HEADERS) - 1))
        self.checked_changed.emit()


def _rounded(p, rect, r, fill, pen=None):
    path = QPainterPath()
    path.addRoundedRect(QRectF(rect), r, r)
    p.fillPath(path, fill)
    if pen is not None:
        p.setPen(pen)
        p.drawPath(path)


class NameDelegate(QStyledItemDelegate):
    """Icône arrondie + nom de l'appli + paquet (police mono) sur deux lignes."""

    def paint(self, p, opt, idx):
        self.initStyleOption(opt, idx)
        st = opt.widget.style() if opt.widget else None
        txt = opt.text
        opt.text = ""
        opt.icon = QIcon()
        if st:
            st.drawControl(QStyle.CE_ItemViewItem, opt, p, opt.widget)
        pkg: Package = idx.data(Qt.UserRole)
        c = style.colors()
        r = opt.rect
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        ic = idx.data(Qt.DecorationRole)
        s = 34
        ir = r.adjusted(4, (r.height() - s) // 2, 0, 0)
        ir.setSize(QSize(s, s))
        if isinstance(ic, QIcon):
            path = QPainterPath()
            path.addRoundedRect(QRectF(ir), 9, 9)
            p.setClipPath(path)
            p.drawPixmap(ir, ic.pixmap(QSize(s * 2, s * 2)))
            p.setClipping(False)
        x = ir.right() + 12
        w = r.right() - x - 6
        f1 = idx.data(Qt.FontRole) or QFont()
        f2 = style.mono_font(8.2)
        fm1, fm2 = QFontMetrics(f1), QFontMetrics(f2)
        total = fm1.height() + 3 + fm2.height()
        y = r.top() + (r.height() - total) // 2
        fg = idx.data(Qt.ForegroundRole)
        p.setFont(f1)
        p.setPen(fg.color() if isinstance(fg, QBrush) else QColor(c["text"]))
        p.drawText(x, y + fm1.ascent(), fm1.elidedText(txt, Qt.ElideRight, w))
        p.setFont(f2)
        p.setPen(QColor("#ff8a8a" if pkg and pkg.deleted else c["muted"]))
        p.drawText(x, y + fm1.height() + 3 + fm2.ascent(), fm2.elidedText(pkg.name if pkg else "", Qt.ElideMiddle, w))
        p.restore()

    def sizeHint(self, opt, idx):
        return QSize(260, ROW_H)


class PillDelegate(QStyledItemDelegate):
    """Version dans une petite étiquette arrondie."""

    def paint(self, p, opt, idx):
        self.initStyleOption(opt, idx)
        txt = opt.text
        opt.text = ""
        st = opt.widget.style() if opt.widget else None
        if st:
            st.drawControl(QStyle.CE_ItemViewItem, opt, p, opt.widget)
        if not txt:
            return
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        f = style.mono_font(8.2)
        fm = QFontMetrics(f)
        maxw = opt.rect.width() - 14
        t = fm.elidedText(txt, Qt.ElideRight, maxw - 14)
        w = fm.horizontalAdvance(t) + 14
        h = fm.height() + 6
        rr = QRectF(opt.rect.left() + 6, opt.rect.center().y() - h / 2 + 1, w, h)
        _rounded(p, rr, 6, QColor("#2563eb"))
        p.setFont(f)
        p.setPen(QColor("#ffffff"))
        p.drawText(rr, Qt.AlignCenter, t)
        p.restore()


class MoreDelegate(QStyledItemDelegate):
    """Bouton ⋯ (menu d'actions de la ligne)."""

    def paint(self, p, opt, idx):
        self.initStyleOption(opt, idx)
        st = opt.widget.style() if opt.widget else None
        if st:
            st.drawControl(QStyle.CE_ItemViewItem, opt, p, opt.widget)
        hover = bool(opt.state & QStyle.State_MouseOver)
        col = style.colors()["text" if hover else "muted"]
        s = 18
        r = opt.rect
        p.drawPixmap(r.center().x() - s // 2, r.center().y() - s // 2, style.icon("dots", col, 36).pixmap(QSize(s, s)))


class AppFilter(QSortFilterProxyModel):
    def __init__(self):
        super().__init__()
        self.mode = "all"
        self.text = ""
        self.setSortRole(Qt.UserRole + 1)
        self.setDynamicSortFilter(False)

    def set_mode(self, m):
        self.mode = m
        self.invalidateFilter()

    def set_text(self, t):
        self.text = t.strip().lower()
        self.invalidateFilter()

    def filterAcceptsRow(self, row, parent):
        p: Package = self.sourceModel().pkgs[row]
        m = self.mode
        if m == "deleted":
            ok = p.deleted
        elif p.deleted:
            ok = False
        elif m == "system":
            ok = p.system
        elif m == "user":
            ok = not p.system
        elif m == "disabled":
            ok = p.disabled
        else:
            ok = True
        if ok and self.text:
            ok = self.text in p.name.lower() or (p.label and self.text in p.label.lower())
        return ok


BACKUP = _("Sauvegarder le fichier d'installation")
ACTIONS = [
    (_("Désactiver"), adbcore.act_disable, True),
    (_("Activer"), adbcore.act_enable, False),
    (_("Désinstaller"), adbcore.act_uninstall, True),
    (_("Restaurer (réinstaller)"), adbcore.act_restore, False),
    (_("Forcer l'arrêt"), adbcore.act_force_stop, False),
    (_("Effacer les données"), adbcore.act_clear, True),
    (_("Effacer le cache"), adbcore.act_clear_cache, False),
    (BACKUP, None, False),
]
COMBO_ACTIONS = [_("Désactiver"), _("Désinstaller"), _("Effacer les données"), _("Effacer le cache"), BACKUP]
WIPE_CAPABLE = (_("Désactiver"), _("Désinstaller"))


class AppsTab(QWidget):
    def __init__(self, ctl, main):
        super().__init__()
        self.ctl = ctl
        self.main = main
        self.model = AppModel()
        self.proxy = AppFilter()
        self.proxy.setSourceModel(self.model)
        self._build()
        ctl.packages_ready.connect(self._on_packages)
        ctl.package_meta.connect(self.model.update_package)
        ctl.device_changed.connect(self._on_device)
        self.model.checked_changed.connect(self._update_counts)

    # -- construction ------------------------------------------------------
    def _build(self):
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self.stack = QStackedWidget()
        outer.addWidget(self.stack)
        page = QWidget()
        self.stack.addWidget(page)
        from .installer import InstallerPage
        self.installer = InstallerPage(self.ctl, self.main, self)
        inst_box = QWidget()
        il = QVBoxLayout(inst_box)
        il.setContentsMargins(18, 16, 18, 12)
        il.addWidget(self.installer)
        self.stack.addWidget(inst_box)
        self._inst_box = inst_box
        lay = QHBoxLayout(page)
        lay.setContentsMargins(20, 18, 20, 14)
        lay.setSpacing(18)

        left = QVBoxLayout()
        left.setSpacing(12)
        top = QHBoxLayout()
        top.setSpacing(12)
        tt = QVBoxLayout()
        tt.setSpacing(2)
        title = QLabel("Applications")
        title.setObjectName("pageTitle")
        tt.addWidget(title)
        self.lbl_total = QLabel(_("Aucun appareil"))
        self.lbl_total.setObjectName("pageSub")
        tt.addWidget(self.lbl_total)
        top.addLayout(tt)
        top.addStretch(1)
        self.cb_all = QCheckBox(_("Tout"))
        self.cb_all.setToolTip(_("Cocher / décocher toutes les applications affichées"))
        self.cb_all.clicked.connect(self._select_all)
        top.addWidget(self.cb_all, 0, Qt.AlignVCenter)
        seg = QFrame()
        seg.setObjectName("segment")
        sgl = QHBoxLayout(seg)
        sgl.setContentsMargins(3, 3, 3, 3)
        sgl.setSpacing(2)
        self.filters = QButtonGroup(self)
        self.filters.setExclusive(True)
        for i, (lab, mode) in enumerate([(_("Toutes"), "all"), (_("Système"), "system"),
                                         (_("Utilisateur"), "user"), (_("Désactivées"), "disabled"),
                                         (_("Supprimées"), "deleted")]):
            rb = QPushButton(lab)
            rb.setObjectName("segBtn")
            rb.setCheckable(True)
            rb.setCursor(Qt.PointingHandCursor)
            rb.setProperty("mode", mode)
            if i == 0:
                rb.setChecked(True)
            self.filters.addButton(rb, i)
            sgl.addWidget(rb)
        self.filters.buttonClicked.connect(lambda b: self._set_mode(b.property("mode")))
        top.addWidget(seg, 0, Qt.AlignVCenter)
        self.filter_box = seg
        left.addLayout(top)

        box = QWidget()
        bl = QVBoxLayout(box)
        bl.setContentsMargins(0, 0, 0, 0)
        bl.setSpacing(0)
        self.view = QTableView()
        self.view.setModel(self.proxy)
        self.view.setSortingEnabled(True)
        self.view.sortByColumn(COL_NAME, Qt.AscendingOrder)
        self.view.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.view.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.view.setMouseTracking(True)
        self.view.verticalHeader().setVisible(False)
        self.view.verticalHeader().setSectionResizeMode(QHeaderView.Fixed)
        self.view.verticalHeader().setDefaultSectionSize(ROW_H)
        self.view.setIconSize(QSize(34, 34))
        self.view.setShowGrid(False)
        self.view.setAlternatingRowColors(False)
        self.view.setWordWrap(False)
        self.view.setFocusPolicy(Qt.NoFocus)
        self.view.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.view.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.view.setItemDelegateForColumn(COL_NAME, NameDelegate(self.view))
        self.view.setItemDelegateForColumn(COL_VERSION, PillDelegate(self.view))
        self.view.setItemDelegateForColumn(COL_MORE, MoreDelegate(self.view))
        h = self.view.horizontalHeader()
        h.setHighlightSections(False)
        h.setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        h.setMinimumSectionSize(30)
        h.setStretchLastSection(False)
        h.setSectionResizeMode(COL_CHECK, QHeaderView.Fixed)
        h.resizeSection(COL_CHECK, 40)
        # le bord entre Application et Version se tire à la souris ; Version prend le reste
        h.setSectionResizeMode(COL_NAME, QHeaderView.Interactive)
        h.resizeSection(COL_NAME, int(config.get("apps_name_width", 330)))
        h.setSectionResizeMode(COL_VERSION, QHeaderView.Stretch)
        h.sectionResized.connect(lambda i, _o, n: i == COL_NAME and config.__setitem__("apps_name_width", n))
        h.setSectionResizeMode(COL_SIZE, QHeaderView.Fixed)
        h.resizeSection(COL_SIZE, 92)
        h.setSectionResizeMode(COL_MORE, QHeaderView.Fixed)
        h.resizeSection(COL_MORE, 44)
        self.view.setContextMenuPolicy(Qt.CustomContextMenu)
        self.view.customContextMenuRequested.connect(self._context_menu)
        self.view.doubleClicked.connect(self._double_click)
        self.view.clicked.connect(self._clicked)
        self.view.selectionModel().selectionChanged.connect(lambda *_: self._update_counts())
        bl.addWidget(self.view, 1)
        self.meta_bar = QProgressBar()
        self.meta_bar.setFixedHeight(3)
        self.meta_bar.setTextVisible(False)
        self.meta_bar.hide()
        bl.addWidget(self.meta_bar)
        left.addWidget(box, 1)
        lay.addLayout(left, 1)
        self._build_selbar(self.view)

        # Colonne d'actions
        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(12)
        b_wiz = QPushButton()
        b_wiz.setObjectName("debloat")
        b_wiz.setMinimumHeight(76)
        b_wiz.setCursor(Qt.PointingHandCursor)
        wl = QHBoxLayout(b_wiz)
        wl.setContentsMargins(14, 10, 12, 10)
        wl.setSpacing(12)
        ic = QLabel()
        ic.setFixedSize(40, 40)
        ic.setAlignment(Qt.AlignCenter)
        ic.setStyleSheet("background: %s; border-radius: 10px;" % ("#1f3a2a" if style.is_dark() else "#d5f0de"))
        ic.setPixmap(style.icon("trash", "#3ddc84" if style.is_dark() else "#15803d", 40).pixmap(QSize(20, 20)))
        ic.setAttribute(Qt.WA_TransparentForMouseEvents)
        self._wiz_icon = ic
        wl.addWidget(ic)
        tx = QVBoxLayout()
        tx.setSpacing(2)
        t1 = QLabel(_("Debloat me =)"))
        t1.setStyleSheet("font-size: 11pt; font-weight: 700; background: transparent;")
        t2 = QLabel(_("Lister et supprimer les logiciels indésirables"))
        t2.setObjectName("greenSub")
        t2.setWordWrap(True)
        for t in (t1, t2):
            t.setAttribute(Qt.WA_TransparentForMouseEvents)
            tx.addWidget(t)
        wl.addLayout(tx, 1)
        b_wiz.clicked.connect(self.open_wizard)
        right.addWidget(b_wiz)
        b_inst = QPushButton(_("Installer des APK…"))
        b_inst.setObjectName("dashed")
        b_inst.setIcon(style.icon("download", style.colors()["text"]))
        b_inst.setCursor(Qt.PointingHandCursor)
        b_inst.clicked.connect(self.show_installer)
        self._b_inst = b_inst
        right.addWidget(b_inst)
        tl = QFrame()
        tl.setObjectName("toolList")
        tll = QVBoxLayout(tl)
        tll.setContentsMargins(6, 6, 6, 6)
        tll.setSpacing(0)
        self._tool_buttons = []
        for label, icn, fn in ((_("Mettre à jour les données"), "refresh", self.ctl.refresh_packages),
                               (_("Charger un preset"), "download", self.load_preset),
                               (_("Enregistrer le preset"), "save", self.save_preset),
                               ("Permissions", "shield", self._permissions_selected),
                               (_("Envoyer des fichiers"), "upload", self.push_files)):
            b = QPushButton(label)
            b.setObjectName("toolItem")
            b.setCursor(Qt.PointingHandCursor)
            b.setIconSize(QSize(16, 16))
            b.setProperty("svg", icn)
            b.clicked.connect(fn)
            cv = QLabel()
            cv.setAttribute(Qt.WA_TransparentForMouseEvents)
            hb = QHBoxLayout(b)
            hb.setContentsMargins(0, 0, 8, 0)
            hb.addStretch(1)
            hb.addWidget(cv)
            b.setProperty("chev", True)
            b._chev = cv
            tll.addWidget(b)
            self._tool_buttons.append(b)
        right.addWidget(tl)
        right.addStretch(1)
        self.cb_wipe = QCheckBox(_("Effacer aussi les données"))
        self.cb_wipe.setToolTip(_("Avec Désactiver ou Désinstaller : efface aussi les données de l'appli"))
        right.addWidget(self.cb_wipe)
        w = QWidget()
        w.setLayout(right)
        w.setFixedWidth(268)
        lay.addWidget(w)
        self.restyle()

    def restyle(self):
        """Couleurs des icônes selon le thème (appelé aussi au changement de thème)."""
        c = style.colors()
        for b in getattr(self, "_tool_buttons", []):
            b.setIcon(style.icon(b.property("svg"), c["muted"]))
            b._chev.setPixmap(style.icon("chevron", c["border2"] if style.is_dark() else c["muted"], 28).pixmap(QSize(14, 14)))
        if hasattr(self, "_b_inst"):
            self._b_inst.setIcon(style.icon("download", c["text"]))
            self._wiz_icon.setStyleSheet("background: %s; border-radius: 10px;" % ("#1f3a2a" if style.is_dark() else "#d5f0de"))
            self._wiz_icon.setPixmap(style.icon("trash", "#3ddc84" if style.is_dark() else "#15803d", 40).pixmap(QSize(20, 20)))
            self._sel_close.setIcon(style.icon("close", c["muted"]))
        self.view.viewport().update()

    # -- barre d'actions de la sélection (flottante, en bas du tableau) ------
    def _build_selbar(self, view):
        bar = QFrame(view)
        bar.setObjectName("selBar")
        from PySide6.QtWidgets import QGraphicsDropShadowEffect
        sh = QGraphicsDropShadowEffect(bar)
        sh.setBlurRadius(30)
        sh.setOffset(0, 10)
        sh.setColor(QColor(0, 0, 0, 140))
        bar.setGraphicsEffect(sh)
        hl = QHBoxLayout(bar)
        hl.setContentsMargins(16, 6, 6, 6)
        hl.setSpacing(6)
        self.lbl_sel = QLabel()
        hl.addWidget(self.lbl_sel)
        sep = QFrame()
        sep.setObjectName("selSep")
        sep.setFixedSize(1, 22)
        hl.addSpacing(6)
        hl.addWidget(sep)
        hl.addSpacing(6)

        def act(name):
            return next((f, c) for n, f, c in ACTIONS if n == name)

        def run(name, wipe_ok=False):
            pkgs = self.target_packages()
            if not pkgs:
                return
            fn, confirm = act(name)
            if fn is None:
                self.backup(pkgs)
            else:
                self.run_action(fn, pkgs, name, confirm, wipe=wipe_ok and self.cb_wipe.isChecked())
        for name, wipe in ((_("Désactiver"), True), (BACKUP, False), (_("Effacer les données"), False)):
            b = QPushButton(_("Extraire l'APK") if name == BACKUP else name)
            b.setCursor(Qt.PointingHandCursor)
            if name == BACKUP:
                b.setToolTip(BACKUP)
            b.clicked.connect(lambda _x=False, n=name, w=wipe: run(n, w))
            hl.addWidget(b)
        more = QPushButton(_("Plus") + "  ▾")
        more.setCursor(Qt.PointingHandCursor)
        mm = QMenu(more)
        for name in (_("Activer"), _("Restaurer (réinstaller)"), _("Forcer l'arrêt"), _("Effacer le cache")):
            mm.addAction(name, lambda n=name: run(n))
        mm.addSeparator()
        mm.addAction(_("Enregistrer le preset"), self.save_preset)
        mm.addAction(_("Copier les noms des paquets"), lambda: QGuiApplication.clipboard().setText(
            "\n".join(p.name for p in self.target_packages())))
        more.setMenu(mm)
        hl.addWidget(more)
        bu = QPushButton(_("Désinstaller"))
        bu.setObjectName("danger")
        bu.setCursor(Qt.PointingHandCursor)
        bu.clicked.connect(lambda: run(_("Désinstaller"), True))
        hl.addWidget(bu)
        cl = QToolButton()
        cl.setToolTip(_("Tout décocher"))
        cl.setIconSize(QSize(14, 14))
        cl.setFixedSize(32, 32)
        cl.clicked.connect(self.clear_checks)
        self._sel_close = cl
        hl.addWidget(cl)
        bar.hide()
        self.sel_bar = bar
        view.installEventFilter(self)

    def eventFilter(self, obj, ev):  # noqa: N802
        if obj is self.view and ev.type() == QEvent.Resize:
            self._place_selbar()
        return False

    def _place_selbar(self):
        b = self.sel_bar
        b.adjustSize()
        v = self.view
        b.move(max(8, (v.width() - b.width()) // 2), v.height() - b.height() - 16)

    def _clicked(self, idx):
        if idx.column() == COL_MORE:
            r = self.view.visualRect(idx)
            self._context_menu(QPoint(r.center().x(), r.center().y()), from_button=True)

    # -- événements --------------------------------------------------------
    def show_installer(self):
        self.installer.refresh()
        self.stack.setCurrentWidget(self._inst_box)

    def show_apps(self):
        self.stack.setCurrentIndex(0)

    def installer_visible(self):
        return self.stack.currentWidget() is self._inst_box

    def _on_device(self, dev):
        serial = dev.serial if dev else None
        if serial != getattr(self, "_serial", None):
            self._serial = serial
            self.model.checked.clear()
            self.cb_wipe.setChecked(False)
        if dev is None or dev.state != "device":
            self.model.set_packages([])
            self._update_counts()

    def _on_packages(self, pkgs):
        sort_col = self.view.horizontalHeader().sortIndicatorSection()
        order = self.view.horizontalHeader().sortIndicatorOrder()
        self.model.set_packages(pkgs)
        self.proxy.sort(sort_col, order)
        self._update_counts()

    def meta_progress(self, n, total):
        if n >= total:
            self.meta_bar.hide()
            self.proxy.invalidate()
            self.proxy.sort(self.view.horizontalHeader().sortIndicatorSection(),
                            self.view.horizontalHeader().sortIndicatorOrder())
            self.main.set_status(_("Noms et icônes à jour"))
        else:
            self.meta_bar.show()
            self.meta_bar.setMaximum(total)
            self.meta_bar.setValue(n)
            if n % 10 == 0:
                self.main.set_status(_("Lecture des noms et icônes… %d/%d") % (n, total))

    def clear_checks(self):
        """Décoche tout et efface la sélection de lignes."""
        self.model.set_checked(list(self.model.checked), False)
        self.view.clearSelection()
        self._update_counts()

    def _set_mode(self, mode):
        self.clear_checks()  # changement de filtre : on repart d'une sélection vide
        self.proxy.set_mode(mode)
        self._update_counts()

    def set_search(self, text):
        self.installer.set_search(text)
        self.proxy.set_text(text)
        self._update_counts()

    def _update_counts(self):
        shown, total = self.proxy.rowCount(), len(self.model.pkgs)
        if not total:
            self.lbl_total.setText(_("Aucune application") if self.ctl.ready else _("Aucun appareil connecté"))
        elif shown == total:
            self.lbl_total.setText(_("%d paquets") % total)
        else:
            self.lbl_total.setText(_("%d affichés sur %d paquets") % (shown, total))
        self.main.set_app_count(total)
        n = len(self.model.checked)
        self.lbl_sel.setText(_("%d sélectionnée") % n if n == 1 else _("%d sélectionnées") % n)
        self.sel_bar.setVisible(n > 0)
        if n:
            self._place_selbar()
            self.sel_bar.raise_()
        vis = [self.proxy.mapToSource(self.proxy.index(r, 0)).row() for r in range(self.proxy.rowCount())]
        allv = bool(vis) and all(self.model.pkgs[r].name in self.model.checked for r in vis)
        self.cb_all.setChecked(allv)

    def _select_all(self, on):
        names = [self.model.pkgs[self.proxy.mapToSource(self.proxy.index(r, 0)).row()].name
                 for r in range(self.proxy.rowCount())]
        self.model.set_checked(names, on)

    # -- sélection ---------------------------------------------------------
    def selected_packages(self) -> list[Package]:
        rows = {self.proxy.mapToSource(i).row() for i in self.view.selectionModel().selectedRows()}
        return [self.model.pkgs[r] for r in sorted(rows)]

    def target_packages(self) -> list[Package]:
        if self.model.checked:
            return [p for p in self.model.pkgs if p.name in self.model.checked]
        return self.selected_packages()

    def _pkg_at(self, proxy_idx) -> Package | None:
        if not proxy_idx.isValid():
            return None
        return self.model.pkgs[self.proxy.mapToSource(proxy_idx).row()]

    def _double_click(self, idx):
        if idx.column() == COL_CHECK:
            return
        p = self._pkg_at(idx)
        if p:
            AppInfoDialog(self.ctl, p, self).exec()

    def _context_menu(self, pos, from_button=False):
        idx = self.view.indexAt(pos)
        p = self._pkg_at(idx)
        if not p:
            return
        sel = self.selected_packages()
        if p not in sel:
            self.view.selectRow(idx.row())
            sel = [p]
        m = QMenu(self)

        def add(text, fn, enabled=True):
            a = QAction(text, m)
            a.setEnabled(enabled)
            a.triggered.connect(fn)
            m.addAction(a)
        add(_("Infos…"), lambda: AppInfoDialog(self.ctl, p, self).exec())
        add(_("Lancer"), lambda: self.run_action(adbcore.act_launch, [p], _("Lancement")), not p.deleted)
        add(_("Permissions…"), lambda: PermissionsDialog(self.ctl, p, self).exec(), not p.deleted)
        m.addSeparator()
        add(_("Cocher"), lambda: self.model.set_checked([x.name for x in sel], True))
        add(_("Décocher"), lambda: self.model.set_checked([x.name for x in sel], False))
        m.addSeparator()
        for name, fn, confirm in ACTIONS:
            if fn is None:
                add(name, lambda: self.backup(sel))
            else:
                add(name, lambda _x=False, f=fn, n=name, c=confirm: self.run_action(f, sel, n, c))
        m.addSeparator()
        add(_("Copier le nom du paquet"), lambda: QGuiApplication.clipboard().setText(
            "\n".join(x.name for x in sel)))
        m.exec(self.view.viewport().mapToGlobal(pos))

    # -- actions -----------------------------------------------------------
    def apply_action(self, name=None):
        name = name or _("Désactiver")
        pkgs = self.target_packages()
        if not pkgs:
            self.main.toast(_("Aucune application cochée."))
            return
        fn, confirm = next((f, c) for n, f, c in ACTIONS if n == name)
        if fn is None:
            self.backup(pkgs)
        else:
            wipe = self.cb_wipe.isChecked() and name in WIPE_CAPABLE
            self.run_action(fn, pkgs, name, confirm, wipe=wipe)

    def run_action(self, fn, pkgs, name, confirm=False, wipe=False):
        if not self.ctl.ready:
            self.main.toast(_("Aucun appareil connecté."))
            return
        if confirm:
            lst = "\n".join("• %s (%s)" % (p.display, p.name) for p in pkgs[:15])
            if len(pkgs) > 15:
                lst += _("\n… et %d autres") % (len(pkgs) - 15)
            extra = _("\n\n⚠ Les données de ces applications seront aussi effacées.") if wipe else ""
            vital = [p.name for p in pkgs if debloat.is_protected_phone(p.name)]
            if vital and not self._is_tv() and fn in (adbcore.act_disable, adbcore.act_uninstall, adbcore.act_clear):
                extra += _("\n\n⚠ ATTENTION : composants vitaux pour un téléphone :\n%s\nLes désactiver peut "
                           "rendre l'appareil inutilisable (appels, contacts, réveil, clavier…).") % "\n".join(
                    "• " + n for n in vital[:10])
            if QMessageBox.question(self, name, _("%s %d application(s) ?\n\n%s%s") % (
                    name, len(pkgs), lst, extra)) != QMessageBox.Yes:
                return
        self.main.set_status("%s…" % name)
        ov = self._overlay_start(_("%s %d applications") % (name, len(pkgs)) if len(pkgs) > 1 else name,
                                 pkgs) if len(pkgs) > 1 else None
        stop = [False]

        def good(r):
            return r.ok and not any(w in r.out for w in ("Failure", "Error", "Exception"))

        def work():
            ok = 0
            for i, p in enumerate(pkgs):
                if stop[0]:
                    break
                self._ov(ov, lambda o, p=p: o.item(p.name, p.display, p.icon, "run"))
                if wipe:
                    self.ctl.log.emit(_(">> Effacer les données : %s") % p.name, "cmd")
                    rc = adbcore.act_clear(p)
                    self.ctl.log.emit(html.escape(rc.text or ""), "out" if good(rc) else "err")
                r = fn(p)
                self.ctl.log.emit(">> %s : %s" % (name, p.name), "cmd")
                if fn is adbcore.act_clear_cache and r.rc == 2:
                    self.ctl.log.emit(_("Vidage du cache appli par appli non supporté avant Android 14 "
                                      "(sans root) : vidage du cache de toutes les applications "
                                      "(pm trim-caches)."), "info")
                    rt = adbcore.trim_all_caches()
                    self.ctl.log.emit(_("[Succès] : caches vidés") if rt.ok else "[Erreur] : " + html.escape(rt.text),
                                      "ok" if rt.ok else "err")
                    return len(pkgs) if rt.ok else 0
                if getattr(r, "note", "") == "root":
                    self.ctl.log.emit(_("Android refuse cette action au shell adb pour ce profil : "
                                        "adb est passé en mode root (adb root) pour la réaliser."), "info")
                elif getattr(r, "note", "") == "noroot":
                    self.ctl.log.emit(_("Android refuse cette action au shell adb pour ce profil et adb ne "
                                        "peut pas passer en root sur cette ROM : désactive l'appli à la place."),
                                      "info")
                if good(r):
                    ok += 1
                    if r.text:
                        self.ctl.log.emit(html.escape(r.text), "out")
                    self._ov(ov, lambda o, p=p, n=i + 1: (o.item(p.name, p.display, p.icon, "ok"), o.set_done(n)))
                else:
                    self.ctl.log.emit("[Erreur] : " + html.escape(r.text or _("échec")), "err")
                    msg = (r.text or _("échec")).strip().splitlines()[-1:] or [""]
                    self._ov(ov, lambda o, p=p, n=i + 1, m=msg[0]: (o.item(p.name, p.display, p.icon, "err", m),
                                                                    o.set_done(n)))
            return ok

        def done(ok):
            if ov is not None:
                ov.finish(_("%s : terminé") % name)
            if isinstance(ok, Exception):
                return
            self.main.toast(_("%s : %d/%d réussie(s)") % (name, ok, len(pkgs)), 4000)
            self.clear_checks()
            if ok == len(pkgs):
                self.ctl.log.emit(_("[Succès] : %s — %d/%d") % (name, ok, len(pkgs)), "ok")
            else:
                self.ctl.log.emit(_("[Erreur] : %s — %d/%d") % (name, ok, len(pkgs)), "err")
            if fn not in (adbcore.act_launch, adbcore.act_force_stop, adbcore.act_clear_cache):
                self.ctl.refresh_packages()
                self.ctl.refresh_ram()
        if ov is not None:
            ov.on_cancel = lambda: stop.__setitem__(0, True)
        self.ctl.submit(work, done=done)

    # -- fenêtre de progression ----------------------------------------------
    def _overlay_start(self, title, items):
        dev = self.ctl.current.label if self.ctl.current else ""
        ov = self.main.overlay
        ov.start(title, _("%s · ne débranche pas l'appareil pendant l'opération") % dev, len(items))
        return ov

    def _ov(self, ov, fn):
        """Met à jour la fenêtre de progression depuis le fil de travail."""
        if ov is not None:
            self.ctl.in_main(lambda _v: fn(ov), None)

    def backup(self, pkgs):
        if not self.ctl.ready or not pkgs:
            return
        dev = self.ctl.current.label
        self.main.set_status(_("Sauvegarde de %d application(s)…") % len(pkgs))
        ov = self._overlay_start(_("Sauvegarder %d applications") % len(pkgs), pkgs) if len(pkgs) > 1 else None
        stop = [False]
        if ov is not None:
            ov.on_cancel = lambda: stop.__setitem__(0, True)

        def work():
            n, last = 0, None
            for i, p in enumerate(pkgs):
                if stop[0]:
                    break
                self._ov(ov, lambda o, p=p: o.item(p.name, p.display, p.icon, "run"))
                self.ctl.log.emit(_(">> Sauvegarde de %s") % p.name, "cmd")
                ok, msg = adbcore.backup_apk(p, dev)
                self.ctl.log.emit(("[Succès] : " if ok else "[Erreur] : ") + html.escape(msg),
                                  "ok" if ok else "err")
                self._ov(ov, lambda o, p=p, k=i + 1, ok=ok, m=msg: (
                    o.item(p.name, p.display, p.icon, "ok" if ok else "err", "" if ok else m), o.set_done(k)))
                n += ok
                if ok:
                    last = msg
            return n, last

        def done(res):
            if ov is not None:
                ov.finish(_("Sauvegarde terminée"))
            if isinstance(res, Exception):
                return
            n, last = res
            self.clear_checks()
            folder = str(Path(last).parent) if last else ""
            self.main.toast(_("%d fichier(s) sauvegardé(s)%s") % (n, ("\n" + folder) if folder else ""), 6000)
        self.ctl.submit(work, done=done)

    def _permissions_selected(self):
        sel = self.selected_packages() or self.target_packages()
        if not sel:
            self.main.toast(_("Sélectionne une application (clic sur sa ligne)."))
            return
        PermissionsDialog(self.ctl, sel[0], self).exec()

    def push_files(self):
        if not self.ctl.ready:
            self.main.toast(_("Aucun appareil connecté."))
            return
        files, _flt = QFileDialog.getOpenFileNames(self, _("Envoyer vers /sdcard/Download"), str(Path.home()))
        if not files:
            return

        def work():
            for f in files:
                self.ctl.adb_logged(["push", f, "/sdcard/Download/"], timeout=3600,
                                    ok_msg=_("%s envoyé dans /sdcard/Download") % Path(f).name)
        self.ctl.submit(work, done=lambda _x: self.main.set_status(_("Envoi terminé")))

    # -- presets -----------------------------------------------------------
    def save_preset(self):
        names = sorted(self.model.checked)
        if not names:
            self.main.toast(_("Coche d'abord les applications à mettre dans le preset."))
            return
        PRESETS_DIR.mkdir(parents=True, exist_ok=True)
        f, _flt = QFileDialog.getSaveFileName(self, _("Enregistrer le preset"),
                                           str(PRESETS_DIR / "preset.json"), _("Preset (*.json)"))
        if not f:
            return
        if not f.endswith(".json"):
            f += ".json"
        Path(f).write_text(json.dumps({"packages": names}, indent=1), encoding="utf-8")
        self.main.set_status(_("Preset enregistré (%d applis)") % len(names))

    def load_preset(self):
        PRESETS_DIR.mkdir(parents=True, exist_ok=True)
        f, _flt = QFileDialog.getOpenFileName(self, _("Charger un preset"), str(PRESETS_DIR),
                                           _("Preset (*.json *.txt)"))
        if not f:
            return
        txt = Path(f).read_text(encoding="utf-8", errors="replace")
        try:
            d = json.loads(txt)
            names = d.get("packages", []) if isinstance(d, dict) else list(d)
        except ValueError:
            names = [ln.strip().replace("package:", "") for ln in txt.splitlines() if ln.strip()]
        self.model.checked.clear()
        self.model.set_checked(names, True)
        found = len(self.model.checked)
        self.main.set_status(_("Preset chargé : %d/%d applis présentes sur l'appareil") % (found, len(names)))

    # -- debloat -----------------------------------------------------------
    def _is_tv(self):
        sp = (getattr(self.ctl, "last_info", None) or {}).get("specs") or {}
        return bool(sp.get("is_tv"))

    def open_wizard(self):
        if not self.model.pkgs:
            self.main.toast(_("Connecte un appareil et attends le chargement des applications."))
            return
        is_tv = self._is_tv()
        dlg = DebloatWizard(self, [p.name for p in self.model.pkgs if not p.deleted and not p.disabled], is_tv)
        if dlg.exec():
            level = dlg.level
            names = [p.name for p in self.model.pkgs
                     if not p.deleted and not p.disabled and debloat.matches_level(p.name, level, is_tv)]
            self.filters.button(0).setChecked(True)
            self._set_mode("all")  # (décoche tout) avant de cocher la sélection du debloat
            self.model.set_checked(names, True)
            self._update_counts()
            self.view.sortByColumn(COL_CHECK, Qt.AscendingOrder)
            self.main.toast(_("%d application(s) cochée(s) (niveau %s). Vérifie la liste puis clique "
                            "sur Désactiver dans la barre du bas.") % (len(names), debloat.LEVELS[level][0]))
