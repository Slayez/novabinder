"""Nova Binder — интерфейс настроек. Дизайн-система: карточки, свитчи, чипы,
кастомные скроллбары, элизис текста, живые слайдеры, тосты. Бэкенд не меняется."""
import os
import re

from PySide6.QtCore import Qt, QTimer, Signal, QRect, QPoint, QSize
from PySide6.QtGui import QPainter, QColor, QFont, QPen
from PySide6.QtWidgets import (QMainWindow, QWidget, QListWidget, QListWidgetItem, QStackedWidget,
                               QHBoxLayout, QVBoxLayout, QGridLayout, QFormLayout, QLabel,
                               QPushButton, QPlainTextEdit, QLineEdit, QCheckBox, QSpinBox,
                               QDialog, QFileDialog, QMessageBox, QMenu, QToolButton,
                               QScrollArea, QFrame, QSplitter, QSlider, QButtonGroup,
                               QSizePolicy, QAbstractSpinBox, QLayout)

from . import APP_NAME, APP_VERSION, winapi
from .models import Reply, ACTIONS, default_replies, new_id
from .panel import TITLES as POINT_TITLES, POINT_ORDER
from .storage import ProfileError

BG = "#141519"
SURFACE = "#1b1e24"
SURFACE2 = "#20232b"
SURFACE3 = "#262a33"
LINE = "#2e323b"
LINE_SOFT = "#262a33"
TEXT = "#e8e8ea"
DIM = "#8f939e"
ACCENT = "#f5c518"
ACCENT_HI = "#ffd43b"
OK = "#3fb950"
BAD = "#e05252"
INFO = "#58a6ff"

THEME = f"""
QWidget {{ background: {BG}; color: {TEXT}; font-family: 'Segoe UI'; font-size: 13px; }}
QFrame#card {{ background: {SURFACE}; border: 1px solid {LINE_SOFT}; border-radius: 12px; }}
QFrame#sidebar {{ background: #171a20; border: 1px solid #23262e; border-radius: 12px; }}
QLabel {{ background: transparent; border: none; }}
QLabel#dim {{ color: {DIM}; font-size: 12px; }}
QLabel#h {{ font-size: 17px; font-weight: 600; color: #f2f3f5; }}
QLabel#section {{ color: {DIM}; font-size: 11px; font-weight: 600; }}
QLabel#logo {{ background: {ACCENT}; color: {BG}; font-size: 16px; font-weight: 700; border-radius: 8px; }}
QLabel#pillOk {{ background: rgba(63,185,80,0.14); color: {OK}; border: 1px solid rgba(63,185,80,0.45);
    border-radius: 10px; padding: 3px 10px; font-size: 11px; font-weight: 600; }}
QLabel#pillBad {{ background: rgba(224,82,82,0.14); color: {BAD}; border: 1px solid rgba(224,82,82,0.45);
    border-radius: 10px; padding: 3px 10px; font-size: 11px; font-weight: 600; }}
QLabel#badge {{ background: {SURFACE3}; color: {DIM}; border-radius: 8px; padding: 2px 8px; font-size: 10px; }}
QLabel#kbd {{ background: {SURFACE3}; border: 1px solid {LINE}; border-radius: 6px; padding: 2px 8px;
    font-size: 11px; color: {ACCENT}; font-family: 'Consolas'; }}
QLabel#statNum {{ font-size: 26px; font-weight: 700; color: {ACCENT}; }}
QLabel#toast {{ background: {SURFACE3}; border: 1px solid {ACCENT}; border-radius: 10px;
    padding: 10px 14px; color: {TEXT}; }}
QPushButton {{ background: {SURFACE2}; border: 1px solid {LINE}; border-radius: 8px;
    padding: 7px 14px; color: {TEXT}; }}
QPushButton:hover {{ background: #2a2e37; border-color: #3a3f4a; }}
QPushButton:pressed {{ background: {ACCENT}; color: {BG}; }}
QPushButton:disabled {{ color: #5b5f6a; background: {SURFACE}; border-color: #23262e; }}
QPushButton#accent {{ background: {ACCENT}; color: {BG}; font-weight: 600; border: none; }}
QPushButton#accent:hover {{ background: {ACCENT_HI}; }}
QPushButton#accent:pressed {{ background: #e0b400; }}
QPushButton#nav {{ background: transparent; border: none; border-left: 3px solid transparent;
    border-radius: 8px; padding: 10px 12px; text-align: left; color: #b6bac2; }}
QPushButton#nav:hover {{ background: {SURFACE2}; color: {TEXT}; }}
QPushButton#nav:checked {{ background: {SURFACE3}; border-left: 3px solid {ACCENT};
    color: {ACCENT}; font-weight: 600; }}
QPushButton#seg {{ background: {SURFACE2}; border: 1px solid {LINE}; padding: 6px 12px; color: {DIM}; }}
QPushButton#seg:checked {{ background: {SURFACE3}; border-color: {ACCENT}; color: {ACCENT}; font-weight: 600; }}
QPushButton[chip="true"] {{ background: {SURFACE2}; border: 1px solid {LINE}; border-radius: 14px;
    padding: 5px 12px; font-size: 12px; color: #b6bac2; }}
QPushButton[chip="true"]:checked {{ background: rgba(245,197,24,0.14); border-color: {ACCENT}; color: {ACCENT}; }}
QPushButton#mini {{ padding: 4px 10px; font-size: 12px; border-radius: 6px; }}
QPushButton#kbdBtn {{ background: {SURFACE2}; border: 1px solid {LINE}; border-radius: 8px;
    color: {ACCENT}; font-family: 'Consolas'; padding: 7px 12px; }}
QPushButton#kbdBtn:hover {{ border-color: {ACCENT}; }}
QLineEdit, QPlainTextEdit, QSpinBox {{ background: {BG}; border: 1px solid {LINE}; border-radius: 8px;
    padding: 7px 10px; selection-background-color: {ACCENT}; selection-color: {BG}; }}
QLineEdit:focus, QPlainTextEdit:focus, QSpinBox:focus {{ border-color: {ACCENT}; }}
QListWidget {{ background: transparent; border: none; outline: none; }}
QListWidget::item {{ background: {SURFACE2}; border: 1px solid {LINE_SOFT}; border-radius: 10px; margin: 3px 2px; }}
QListWidget::item:selected {{ background: {SURFACE3}; border-color: {ACCENT}; }}
QListWidget::item:hover {{ border-color: #3a3f4a; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: #33363f; border-radius: 5px; min-height: 28px; }}
QScrollBar::handle:vertical:hover {{ background: {ACCENT}; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: #33363f; border-radius: 5px; min-width: 28px; }}
QScrollBar::handle:horizontal:hover {{ background: {ACCENT}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QScrollArea {{ background: transparent; border: none; }}
QSplitter::handle {{ background: #23262e; width: 2px; }}
QStatusBar {{ background: #171a20; color: {DIM}; border-top: 1px solid #23262e; }}
QSlider::groove:horizontal {{ height: 4px; background: {LINE}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {ACCENT}; border-radius: 2px; }}
QSlider::handle:horizontal {{ width: 14px; height: 14px; margin: -5px 0; background: {ACCENT}; border-radius: 7px; }}
QSlider::handle:horizontal:hover {{ background: {ACCENT_HI}; }}
QMenu {{ background: {SURFACE}; border: 1px solid {LINE}; border-radius: 8px; padding: 4px; }}
QMenu::item {{ padding: 6px 18px; border-radius: 6px; }}
QMenu::item:selected {{ background: {SURFACE3}; color: {ACCENT}; }}
QToolTip {{ background: {SURFACE3}; color: {TEXT}; border: 1px solid #3a3f4a; padding: 6px; }}
QDialog {{ background: {BG}; }}
"""


def card():
    f = QFrame()
    f.setObjectName("card")
    return f


def section(text):
    lbl = QLabel(text.upper())
    lbl.setObjectName("section")
    return lbl


def dim(text, wrap=False):
    lbl = QLabel(text)
    lbl.setObjectName("dim")
    lbl.setWordWrap(wrap)
    return lbl


class ElidedLabel(QLabel):
    def __init__(self, text="", parent=None):
        super().__init__(parent)
        self._full = ""
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self.setMinimumWidth(0)
        self.setFull(text)

    def setFull(self, text):
        self._full = text or ""
        self.setToolTip(self._full)
        self._elide()

    def _elide(self):
        fm = self.fontMetrics()
        self.setText(fm.elidedText(self._full, Qt.ElideRight, max(10, self.width() - 2)))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._elide()


class Switch(QCheckBox):
    def __init__(self, text=""):
        super().__init__(text)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(24)

    def sizeHint(self):
        fm = self.fontMetrics()
        return QSize(52 + fm.horizontalAdvance(self.text()) + 6, 24)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        h = self.height()
        track = QRect(0, (h - 20) // 2, 40, 20)
        on = self.isChecked()
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(ACCENT if on else "#3a3d46"))
        p.drawRoundedRect(track, 10, 10)
        knob_x = 22 if on else 2
        p.setBrush(QColor(BG if on else "#cfd2da"))
        p.drawEllipse(QRect(knob_x, (h - 16) // 2, 16, 16))
        p.setPen(QColor(TEXT if self.isEnabled() else "#5b5f6a"))
        p.drawText(QRect(50, 0, self.width() - 50, h), Qt.AlignVCenter | Qt.AlignLeft, self.text())


class HoldButton(QPushButton):
    held = Signal()

    def __init__(self, text):
        super().__init__(text)
        self._text = text
        self._progress = 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(40)
        self._timer.timeout.connect(self._tick)
        self.pressed.connect(self._start)
        self.released.connect(self._reset)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(34)

    def _start(self):
        self._progress = 0.0
        self._timer.start()

    def _tick(self):
        self._progress += 0.04 / 0.9
        if self._progress >= 1.0:
            self._reset()
            self.held.emit()
        else:
            self.setText("Держите… %d%%" % int(self._progress * 100))
            self.update()

    def _reset(self):
        self._timer.stop()
        self._progress = 0.0
        self.setText(self._text)
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = self.rect().adjusted(0, 0, -1, -1)
        p.setBrush(QColor("#2a1d20"))
        p.setPen(QPen(QColor("#5a3236"), 1))
        p.drawRoundedRect(r, 8, 8)
        if self._progress > 0:
            p.setClipRect(QRect(0, 0, int(self.width() * self._progress), self.height()))
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(224, 82, 82, 70))
            p.drawRoundedRect(r, 8, 8)
            p.setClipping(False)
        p.setPen(QColor(BAD))
        p.drawText(self.rect(), Qt.AlignCenter, self.text())


class FlowLayout(QLayout):
    def __init__(self, parent=None, margin=0, hspacing=6, vspacing=6):
        super().__init__(parent)
        self._items = []
        self._h = hspacing
        self._v = vspacing
        self.setContentsMargins(margin, margin, margin, margin)

    def addItem(self, item):
        self._items.append(item)

    def count(self):
        return len(self._items)

    def itemAt(self, i):
        return self._items[i] if 0 <= i < len(self._items) else None

    def takeAt(self, i):
        return self._items.pop(i) if 0 <= i < len(self._items) else None

    def expandingDirections(self):
        orient = getattr(Qt, "Orientations", None)
        return orient(0) if orient is not None else 0

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, w):
        return self._layout(QRect(0, 0, w, 0), True)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._layout(rect, False)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        s = QSize()
        for it in self._items:
            s = s.expandedTo(it.minimumSize())
        m = self.contentsMargins()
        return s + QSize(m.left() + m.right(), m.top() + m.bottom())

    def _layout(self, rect, test):
        m = self.contentsMargins()
        x = rect.x() + m.left()
        y = rect.y() + m.top()
        line_h = 0
        for it in self._items:
            w = it.sizeHint().width()
            h = it.sizeHint().height()
            if x + w > rect.right() - m.right() and line_h > 0:
                x = rect.x() + m.left()
                y += line_h + self._v
                line_h = 0
            if not test:
                it.setGeometry(QRect(QPoint(x, y), QSize(w, h)))
            x += w + self._h
            line_h = max(line_h, h)
        return y + line_h + m.bottom() - rect.y()


def chip_row(widgets):
    w = QWidget()
    lay = FlowLayout(w, 0, 6, 6)
    for x in widgets:
        lay.addWidget(x)
    sp = QSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)
    sp.setHeightForWidth(True)
    w.setSizePolicy(sp)
    return w


class HotkeyDialog(QDialog):
    def __init__(self, parent, current):
        super().__init__(parent)
        self.setWindowTitle("Сочетание клавиш")
        self.result_text = None
        self.setStyleSheet(THEME)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 18, 18, 18)
        lay.addWidget(QLabel("Нажмите сочетание.\nBackspace — убрать, Esc — отмена."))
        self.preview = QLabel(current or "—")
        self.preview.setObjectName("kbd")
        self.preview.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.preview)
        self.hint = dim("")
        lay.addWidget(self.hint)
        self.setMinimumWidth(340)

    def keyPressEvent(self, event):
        key = event.key()
        if key == Qt.Key_Escape:
            self.reject()
            return
        if key in (Qt.Key_Backspace, Qt.Key_Delete):
            self.result_text = ""
            self.accept()
            return
        if key in (Qt.Key_Control, Qt.Key_Shift, Qt.Key_Alt, Qt.Key_Meta):
            return
        mods = event.modifiers()
        parts = []
        if mods & Qt.ControlModifier:
            parts.append("Ctrl")
        if mods & Qt.AltModifier:
            parts.append("Alt")
        if mods & Qt.MetaModifier:
            parts.append("Win")
        if Qt.Key_A <= key <= Qt.Key_Z:
            main = chr(key)
        elif Qt.Key_0 <= key <= Qt.Key_9:
            main = chr(key)
        elif Qt.Key_F1 <= key <= Qt.Key_F24:
            main = "F%d" % (key - Qt.Key_F1 + 1)
        else:
            main = {Qt.Key_Space: "Space", Qt.Key_Tab: "Tab", Qt.Key_Home: "Home",
                    Qt.Key_End: "End", Qt.Key_Insert: "Insert"}.get(key)
            if main is None:
                self.hint.setText("Эта клавиша не поддерживается.")
                return
        is_f = main.startswith("F") and main[1:].isdigit()
        hard = bool(mods & (Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier))
        shift_ok = (mods & Qt.ShiftModifier) and (main.isdigit() or is_f)
        if not (hard or shift_ok or (is_f and not mods)):
            self.hint.setText("Нужен Ctrl/Alt/Win, либо Shift+цифра/F, либо F-клавиша.")
            return
        if mods & Qt.ShiftModifier:
            parts.insert(0, "Shift")
        parts.append(main)
        self.result_text = "+".join(parts)
        self.accept()


class HotkeyEdit(QPushButton):
    changed = Signal(str)

    def __init__(self, value):
        super().__init__(value or "Не задано")
        self.setObjectName("kbdBtn")
        self._value = value or ""
        self.clicked.connect(self._edit)

    def _edit(self):
        dlg = HotkeyDialog(self.window(), self._value)
        if dlg.exec() == QDialog.Accepted:
            self._value = dlg.result_text or ""
            self.setText(self._value or "Не задано")
            self.changed.emit(self._value)

    def value(self):
        return self._value


class ReplyItemWidget(QWidget):
    def __init__(self, reply):
        super().__init__()
        self.setFixedHeight(58)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 7, 10, 7)
        lay.setSpacing(3)
        top = QHBoxLayout()
        top.setSpacing(6)
        name = ElidedLabel(reply.name)
        name.setStyleSheet("font-weight:600;")
        top.addWidget(name, 1)
        if reply.hotkey:
            k = QLabel(reply.hotkey)
            k.setObjectName("kbd")
            top.addWidget(k)
        if reply.on_panel:
            dot = QLabel("●")
            dot.setStyleSheet("color:%s; font-size:9px;" % ACCENT)
            dot.setToolTip("На панели")
            top.addWidget(dot)
        lay.addLayout(top)
        prev = ElidedLabel(reply.text)
        prev.setObjectName("dim")
        lay.addWidget(prev)


def _scroll(page):
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    area.setWidget(page)
    return area


class RepliesPage(QWidget):
    def __init__(self, controller):
        super().__init__()
        self.c = controller
        self._loading = False
        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(400)
        self._save_timer.timeout.connect(self._flush)

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        split = QSplitter(Qt.Horizontal)
        split.setChildrenCollapsible(False)

        left = card()
        left.setMinimumWidth(280)
        lv = QVBoxLayout(left)
        lv.setContentsMargins(12, 12, 12, 12)
        lv.setSpacing(8)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Поиск по ответам…")
        self.search.textChanged.connect(lambda _: self.reload())
        lv.addWidget(self.search)
        seg = QHBoxLayout()
        seg.setSpacing(6)
        self.tab_all = QPushButton("Все")
        self.tab_panel = QPushButton("На панели")
        for t in (self.tab_all, self.tab_panel):
            t.setObjectName("seg")
            t.setCheckable(True)
        grp = QButtonGroup(self)
        grp.setExclusive(True)
        grp.addButton(self.tab_all)
        grp.addButton(self.tab_panel)
        self.tab_all.setChecked(True)
        self.tab_all.clicked.connect(lambda: self.reload())
        self.tab_panel.clicked.connect(lambda: self.reload())
        seg.addWidget(self.tab_all)
        seg.addWidget(self.tab_panel)
        seg.addStretch(1)
        lv.addLayout(seg)
        self.list = QListWidget()
        self.list.currentRowChanged.connect(self._load_current)
        lv.addWidget(self.list, 1)
        btns = QGridLayout()
        btns.setSpacing(6)
        self.btn_add = QPushButton("＋ Добавить")
        self.btn_add.setObjectName("accent")
        self.btn_add.clicked.connect(self._add)
        self.btn_copy = QPushButton("Копия")
        self.btn_copy.clicked.connect(self._copy)
        self.btn_del = HoldButton("Удалить")
        self.btn_del.held.connect(self._delete)
        self.btn_up = QPushButton("↑")
        self.btn_up.clicked.connect(lambda: self._move(-1))
        self.btn_down = QPushButton("↓")
        self.btn_down.clicked.connect(lambda: self._move(1))
        self.btn_tpl = QToolButton()
        self.btn_tpl.setText("Шаблоны ▾")
        self.btn_tpl.setPopupMode(QToolButton.InstantPopup)
        self.btn_tpl.setStyleSheet("QToolButton{background:%s;border:1px solid %s;border-radius:8px;"
                                   "padding:7px 12px;} QToolButton:hover{border-color:%s;}"
                                   % (SURFACE2, LINE, ACCENT))
        menu = QMenu(self.btn_tpl)
        for tpl in default_replies():
            menu.addAction(tpl.name, lambda t=tpl: self._add_template(t))
        self.btn_tpl.setMenu(menu)
        self.btn_test = QPushButton("▶ Тест ответа")
        self.btn_test.clicked.connect(self._test)
        btns.addWidget(self.btn_add, 0, 0)
        btns.addWidget(self.btn_copy, 0, 1)
        btns.addWidget(self.btn_del, 0, 2)
        btns.addWidget(self.btn_up, 1, 0)
        btns.addWidget(self.btn_down, 1, 1)
        btns.addWidget(self.btn_tpl, 1, 2)
        btns.addWidget(self.btn_test, 2, 0, 1, 3)
        lv.addLayout(btns)
        split.addWidget(left)

        right_inner = QWidget()
        rv = QVBoxLayout(right_inner)
        rv.setContentsMargins(16, 16, 16, 16)
        rv.setSpacing(10)
        rv.addWidget(section("Основное"))
        form = QFormLayout()
        form.setSpacing(8)
        self.ed_name = QLineEdit()
        self.ed_name.textEdited.connect(self._dirty)
        form.addRow("Название", self.ed_name)
        rv.addLayout(form)
        rv.addWidget(section("Текст ответа"))
        self.ed_text = QPlainTextEdit()
        self.ed_text.setMinimumHeight(150)
        self.ed_text.textChanged.connect(self._text_changed)
        rv.addWidget(self.ed_text)
        cnt = QHBoxLayout()
        self.lbl_count = dim("0 знаков")
        cnt.addWidget(self.lbl_count)
        cnt.addStretch(1)
        rv.addLayout(cnt)
        chips = []
        for t in ("{админ}", "{время}", "{дата}", "{сервер}"):
            b = QPushButton(t)
            b.setProperty("chip", True)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, x=t: self.ed_text.insertPlainText(x))
            chips.append(b)
        rv.addWidget(chip_row(chips))
        rv.addWidget(section("Поведение"))
        self.chk_panel = Switch("Показывать на панели")
        self.chk_send = Switch("Отправлять сразу (Enter после вставки)")
        self.chk_stats = Switch("Засчитывать в статистику")
        for s in (self.chk_panel, self.chk_send, self.chk_stats):
            s.toggled.connect(self._dirty)
            rv.addWidget(s)
        grid = QGridLayout()
        grid.setSpacing(8)
        grid.addWidget(dim("Сокращение"), 0, 0)
        self.ed_abbr = QLineEdit()
        self.ed_abbr.setPlaceholderText("Например, gg")
        self.ed_abbr.textEdited.connect(self._dirty)
        grid.addWidget(self.ed_abbr, 0, 1)
        grid.addWidget(dim("Сочетание клавиш"), 1, 0)
        self.ed_hotkey = HotkeyEdit("")
        self.ed_hotkey.changed.connect(lambda _: self._dirty())
        grid.addWidget(self.ed_hotkey, 1, 1)
        grid.setColumnStretch(1, 1)
        rv.addLayout(grid)
        rv.addWidget(section("Действия после ответа"))
        self.action_checks = {}
        act = []
        for aid, title in ACTIONS:
            b = QPushButton(title)
            b.setProperty("chip", True)
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.toggled.connect(self._dirty)
            self.action_checks[aid] = b
            act.append(b)
        rv.addWidget(chip_row(act))
        rv.addStretch(1)
        right = _scroll(right_inner)
        split.addWidget(right)
        split.setStretchFactor(0, 0)
        split.setStretchFactor(1, 1)
        split.setSizes([330, 640])
        root.addWidget(split)
        self.reload()

    def reload(self):
        current = self.current_reply()
        cur_id = current.id if current else None
        self._loading = True
        self.list.clear()
        only_panel = self.tab_panel.isChecked()
        q = self.search.text().strip().lower()
        for r in self.c.storage.replies:
            if only_panel and not r.on_panel:
                continue
            if q and q not in (r.name + " " + r.text + " " + r.abbr).lower():
                continue
            item = QListWidgetItem()
            w = ReplyItemWidget(r)
            item.setSizeHint(QSize(0, 62))
            item.setData(Qt.UserRole, r.id)
            self.list.addItem(item)
            self.list.setItemWidget(item, w)
            if r.id == cur_id:
                self.list.setCurrentItem(item)
        self._loading = False
        if self.list.currentRow() < 0 and self.list.count():
            self.list.setCurrentRow(0)
        self._load_current()

    def current_reply(self):
        item = self.list.currentItem()
        if item is None:
            return None
        rid = item.data(Qt.UserRole)
        return next((r for r in self.c.storage.replies if r.id == rid), None)

    def _load_current(self):
        if self._loading:
            return
        r = self.current_reply()
        self._loading = True
        enabled = r is not None
        for w in (self.ed_name, self.ed_text, self.ed_abbr, self.ed_hotkey,
                  self.chk_panel, self.chk_send, self.chk_stats, self.btn_copy,
                  self.btn_del, self.btn_up, self.btn_down, self.btn_test):
            w.setEnabled(enabled)
        for b in self.action_checks.values():
            b.setEnabled(enabled)
        if r:
            self.ed_name.setText(r.name)
            self.ed_text.setPlainText(r.text)
            self.ed_abbr.setText(r.abbr)
            self.ed_hotkey.setText(r.hotkey or "Не задано")
            self.ed_hotkey._value = r.hotkey
            self.chk_panel.setChecked(r.on_panel)
            self.chk_send.setChecked(r.send_now)
            self.chk_stats.setChecked(r.count_stats)
            for aid, b in self.action_checks.items():
                b.setChecked(aid in r.actions)
            self.lbl_count.setText("%d знаков" % len(r.text))
        self._loading = False

    def _text_changed(self):
        self.lbl_count.setText("%d знаков" % len(self.ed_text.toPlainText()))
        self._dirty()

    def _dirty(self):
        if self._loading:
            return
        r = self.current_reply()
        if r is None:
            return
        r.name = self.ed_name.text()
        r.text = self.ed_text.toPlainText()
        r.abbr = self.ed_abbr.text().strip()
        r.hotkey = self.ed_hotkey.value()
        r.on_panel = self.chk_panel.isChecked()
        r.send_now = self.chk_send.isChecked()
        r.count_stats = self.chk_stats.isChecked()
        r.actions = [aid for aid, b in self.action_checks.items() if b.isChecked()]
        self._save_timer.start()

    def _flush(self):
        self.c.storage.save()
        self.c.panel.rebuild()
        self.c.refresh_hotkeys()
        rid = self.current_reply().id if self.current_reply() else None
        self._loading = True
        for i in range(self.list.count()):
            item = self.list.item(i)
            r = next((x for x in self.c.storage.replies if x.id == item.data(Qt.UserRole)), None)
            if r:
                w = ReplyItemWidget(r)
                item.setSizeHint(QSize(0, 62))
                self.list.setItemWidget(item, w)
                if r.id == rid:
                    self.list.setCurrentItem(item)
        self._loading = False

    def _select_id(self, rid):
        for i in range(self.list.count()):
            if self.list.item(i).data(Qt.UserRole) == rid:
                self.list.setCurrentRow(i)
                return

    def _add(self):
        r = Reply(id=new_id(), name="Новый ответ", text="")
        self.c.storage.replies.append(r)
        self._flush()
        self.reload()
        self._select_id(r.id)

    def _add_template(self, tpl):
        tpl.id = new_id()
        tpl.hotkey = ""
        self.c.storage.replies.append(tpl)
        self._flush()
        self.reload()
        self._select_id(tpl.id)

    def _copy(self):
        import copy
        r = self.current_reply()
        if r is None:
            return
        dup = copy.deepcopy(r)
        dup.id = new_id()
        dup.name += " (копия)"
        dup.hotkey = ""
        self.c.storage.replies.append(dup)
        self._flush()
        self.reload()
        self._select_id(dup.id)

    def _delete(self):
        r = self.current_reply()
        if r is None:
            return
        self.c.storage.replies.remove(r)
        self._flush()
        self.reload()

    def _move(self, delta):
        r = self.current_reply()
        if r is None:
            return
        reps = self.c.storage.replies
        i = reps.index(r)
        j = i + delta
        if 0 <= j < len(reps):
            reps[i], reps[j] = reps[j], reps[i]
            self._flush()
            self.reload()
            self._select_id(r.id)

    def _test(self):
        r = self.current_reply()
        if r:
            self._flush()
            self.c.trigger_reply(r.id, test=True)


class PanelPage(QWidget):
    """Диагностика новой админ-панели: якорь, монитор и все точки нажатий."""

    def __init__(self, controller):
        super().__init__()
        self.c = controller
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)

        head = card()
        hv = QVBoxLayout(head)
        hv.setContentsMargins(16, 14, 16, 14)
        hv.setSpacing(8)
        row = QHBoxLayout()
        title = QLabel("Панель администратора")
        title.setObjectName("h")
        row.addWidget(title)
        row.addStretch(1)
        self.pill = QLabel("")
        row.addWidget(self.pill)
        hv.addLayout(row)
        hv.addWidget(dim(
            "Определение идёт по экрану, а не по активному окну. Биндер ищет сплошную "
            "жёлтую кнопку «Закрыть обращение» в нижней части экрана, а поле ответа, "
            "«Ответить» и все действия считает от неё. Поэтому работает и с игрой, и с "
            "отдельным окном браузера, на любом разрешении и масштабе. OCR не используется.", True))
        self.lbl_geo = dim("", True)
        hv.addWidget(self.lbl_geo)
        root.addWidget(head)

        body = card()
        bv = QVBoxLayout(body)
        bv.setContentsMargins(10, 10, 10, 10)
        bv.setSpacing(4)
        self.rows = QVBoxLayout()
        self.rows.setSpacing(4)
        bv.addLayout(self.rows)
        root.addWidget(body, 1)

        foot = card()
        fv = QVBoxLayout(foot)
        fv.setContentsMargins(12, 10, 12, 10)
        fv.setSpacing(8)
        line = QHBoxLayout()
        line.setSpacing(8)
        chk = QPushButton("Проверить сейчас")
        chk.setObjectName("accent")
        chk.clicked.connect(self._check_detect)
        line.addWidget(chk)
        b_show = QPushButton("Показать/скрыть панель")
        b_show.clicked.connect(self.c.toggle_panel_visibility)
        line.addWidget(b_show)
        b_edit = QPushButton("Редактор оверлея")
        b_edit.clicked.connect(self.c.toggle_editor)
        line.addWidget(b_edit)
        line.addStretch(1)
        fv.addLayout(line)
        self.lbl_detect = dim("", True)
        fv.addWidget(self.lbl_detect)
        root.addWidget(foot)
        self._last_key = None
        self._timer = QTimer(self)
        self._timer.setInterval(700)
        self._timer.timeout.connect(self._tick)
        self.reload()

    def showEvent(self, event):
        super().showEvent(event)
        self._timer.start()
        self._tick()

    def hideEvent(self, event):
        self._timer.stop()
        super().hideEvent(event)

    def _tick(self):
        geo = self.c.detector.panel_geometry()
        key = (bool(self.c.detector.state() and geo is not None),
               geo.box if geo is not None else None)
        if key != self._last_key:
            self.reload()

    def _set_pill(self, ok, text):
        self.pill.setText(text)
        self.pill.setObjectName("pillOk" if ok else "pillBad")
        self.pill.style().unpolish(self.pill)
        self.pill.style().polish(self.pill)

    def _clear(self):
        while self.rows.count():
            item = self.rows.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def reload(self):
        geo = self.c.detector.panel_geometry()
        found = bool(self.c.detector.state() and geo is not None)
        self._last_key = (found, geo.box if geo is not None else None)
        self._set_pill(found, "Панель найдена" if found else "Репорт не открыт")
        self._clear()
        if geo is None:
            self.lbl_geo.setText("Якорь пока не найден. Откройте любое обращение — "
                                 "список обращений не считается открытым репортом.")
            self.rows.addStretch(1)
            return
        x, y, w, h = geo.box
        mx, my, mw, mh = geo.monitor
        sx, sy = geo.scale
        self.lbl_geo.setText(
            "Монитор: %d×%d в (%d, %d) · якорь: %d×%d в (%d, %d) · масштаб: %.2f×%.2f" %
            (mw, mh, mx, my, w, h, x, y, sx, sy))
        for key in POINT_ORDER:
            point = geo.point(key)
            row = QWidget()
            row.setStyleSheet("background:%s; border-radius:8px;" % SURFACE2)
            rl = QHBoxLayout(row)
            rl.setContentsMargins(10, 6, 10, 6)
            rl.setSpacing(8)
            dot = QLabel("●")
            dot.setStyleSheet("color:%s; font-size:9px;" % (ACCENT if key in
                                                            ("input", "answer", "close") else INFO))
            rl.addWidget(dot)
            name = ElidedLabel(POINT_TITLES[key])
            rl.addWidget(name, 3)
            coord = QLabel("x=%d  y=%d" % point)
            coord.setObjectName("kbd")
            rl.addWidget(coord)
            self.rows.addWidget(row)
        self.rows.addStretch(1)

    def _check_detect(self):
        geo = self.c.detector.check_now()
        self.reload()
        if geo is None:
            self.lbl_detect.setText("Не найдено. Откройте именно обращение (не список) "
                                    "и нажмите ещё раз.")
        else:
            self.lbl_detect.setText("Найдено. Клики будут рассчитаны от жёлтой кнопки.")


class CommandsPage(QWidget):
    def __init__(self, controller):
        super().__init__()
        self.c = controller
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        split = QSplitter(Qt.Horizontal)
        split.setChildrenCollapsible(False)
        left = card()
        left.setMinimumWidth(260)
        lv = QVBoxLayout(left)
        lv.setContentsMargins(12, 12, 12, 12)
        lv.setSpacing(8)
        self.list = QListWidget()
        self.list.currentRowChanged.connect(self._load)
        lv.addWidget(self.list, 1)
        btns = QHBoxLayout()
        btns.setSpacing(6)
        add = QPushButton("＋ Добавить")
        add.setObjectName("accent")
        add.clicked.connect(self._add)
        rem = HoldButton("Удалить")
        rem.held.connect(self._remove)
        btns.addWidget(add)
        btns.addWidget(rem)
        lv.addLayout(btns)
        split.addWidget(left)
        right = card()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(16, 16, 16, 16)
        rv.setSpacing(10)
        rv.addWidget(section("Команда"))
        form = QFormLayout()
        form.setSpacing(8)
        self.ed_name = QLineEdit()
        self.ed_name.textEdited.connect(self._dirty)
        form.addRow("Название", self.ed_name)
        self.ed_tpl = QLineEdit()
        self.ed_tpl.setPlaceholderText("/mute {id} {minutes} {reason}")
        self.ed_tpl.textEdited.connect(self._dirty)
        form.addRow("Шаблон", self.ed_tpl)
        rv.addLayout(form)
        rv.addWidget(dim("Параметры в фигурных скобках спрашиваются перед отправкой. Команда уходит "
                         "в чат игры (клавиша чата — в настройках). Список отредактируйте под "
                         "команды своего сервера.", True))
        send = QPushButton("▶ Отправить команду")
        send.setObjectName("accent")
        send.clicked.connect(self._send)
        rv.addWidget(send)
        rv.addStretch(1)
        split.addWidget(right)
        split.setSizes([300, 620])
        root.addWidget(split)
        self._loading = False
        self.reload()

    def reload(self):
        self._loading = True
        self.list.clear()
        for cmd in self.c.storage.commands:
            self.list.addItem(cmd.get("name", "?"))
        self._loading = False
        if self.list.count():
            self.list.setCurrentRow(0)

    def _current(self):
        i = self.list.currentRow()
        if 0 <= i < len(self.c.storage.commands):
            return self.c.storage.commands[i]
        return None

    def _load(self):
        if self._loading:
            return
        cmd = self._current()
        self._loading = True
        self.ed_name.setText(cmd.get("name", "") if cmd else "")
        self.ed_tpl.setText(cmd.get("template", "") if cmd else "")
        self._loading = False

    def _dirty(self):
        if self._loading:
            return
        cmd = self._current()
        if cmd is None:
            return
        cmd["name"] = self.ed_name.text()
        cmd["template"] = self.ed_tpl.text()
        self.c.storage.save()
        i = self.list.currentRow()
        self._loading = True
        self.list.item(i).setText(cmd["name"] or "?")
        self._loading = False

    def _add(self):
        self.c.storage.commands.append({"name": "Новая команда", "template": "/"})
        self.c.storage.save()
        self.reload()
        self.list.setCurrentRow(len(self.c.storage.commands) - 1)

    def _remove(self):
        cmd = self._current()
        if cmd:
            self.c.storage.commands.remove(cmd)
            self.c.storage.save()
            self.reload()

    def _send(self):
        cmd = self._current()
        if not cmd:
            return
        template = cmd.get("template", "")
        params = list(dict.fromkeys(re.findall(r"\{(\w+)\}", template)))
        values = {}
        if params:
            dlg = QDialog(self)
            dlg.setWindowTitle(cmd.get("name", "Команда"))
            dlg.setStyleSheet(THEME)
            lay = QFormLayout(dlg)
            lay.setContentsMargins(16, 16, 16, 16)
            edits = {}
            for p in params:
                e = QLineEdit()
                edits[p] = e
                lay.addRow(p, e)
            ok = QPushButton("Отправить")
            ok.setObjectName("accent")
            ok.clicked.connect(dlg.accept)
            lay.addRow(ok)
            if dlg.exec() != QDialog.Accepted:
                return
            values = {p: e.text() for p, e in edits.items()}
        rendered = template
        for p, v in values.items():
            rendered = rendered.replace("{%s}" % p, v)
        self.c.run_command(rendered)


class ChartWidget(QWidget):
    def __init__(self):
        super().__init__()
        self.data = []
        self.setMinimumHeight(190)

    def set_data(self, data):
        self.data = data
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if not self.data:
            return
        n = len(self.data)
        top, bottom, left, right = 18, 26, 34, 10
        w = self.width() - left - right
        h = self.height() - top - bottom
        mx = max(1, max(v for _, v in self.data))
        p.setFont(QFont("Segoe UI", 8))
        for g in range(4):
            y = top + h - h * g / 3
            p.setPen(QPen(QColor("#23262e"), 1))
            p.drawLine(left, int(y), left + w, int(y))
            p.setPen(QColor(DIM))
            p.drawText(0, int(y) - 7, left - 6, 14, Qt.AlignRight | Qt.AlignVCenter,
                       str(round(mx * g / 3)))
        bw = w / n
        for i, (day, v) in enumerate(self.data):
            bh = max(2, round(h * v / mx)) if v else 2
            x = left + i * bw
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(ACCENT if i == n - 1 else "#3a3f4a"))
            p.drawRoundedRect(int(x + 3), top + h - bh, max(3, int(bw - 6)), bh, 3, 3)
            p.setPen(QColor(DIM))
            if i % 2 == 0 or i == n - 1:
                p.drawText(int(x), self.height() - 18, int(bw), 14, Qt.AlignCenter,
                           day[8:] + "." + day[5:7])
            if v:
                p.setPen(QColor(TEXT))
                p.drawText(int(x), top + h - bh - 16, int(bw), 14, Qt.AlignCenter, str(v))


class ReplyBar(QWidget):
    def __init__(self):
        super().__init__()
        self.ratio = 0.0
        self.setFixedHeight(8)
        self.setMinimumWidth(120)

    def setRatio(self, r):
        self.ratio = max(0.0, min(1.0, r))
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(SURFACE3))
        p.drawRoundedRect(self.rect(), 4, 4)
        if self.ratio > 0:
            p.setBrush(QColor(ACCENT))
            p.drawRoundedRect(QRect(0, 0, max(8, int(self.width() * self.ratio)), self.height()), 4, 4)


class StatsPage(QWidget):
    def __init__(self, controller):
        super().__init__()
        self.c = controller
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)
        head = QLabel("Статистика ответов")
        head.setObjectName("h")
        root.addWidget(head)
        cards = QHBoxLayout()
        cards.setSpacing(12)
        self.stat_today = self._stat("Сегодня")
        self.stat_session = self._stat("Смена")
        self.stat_total = self._stat("Всего")
        for w in (self.stat_today, self.stat_session, self.stat_total):
            cards.addWidget(w)
        root.addLayout(cards)
        ch = card()
        cv = QVBoxLayout(ch)
        cv.setContentsMargins(14, 12, 14, 12)
        cv.addWidget(section("Последние 14 дней"))
        self.chart = ChartWidget()
        cv.addWidget(self.chart)
        root.addWidget(ch)
        per = card()
        pv = QVBoxLayout(per)
        pv.setContentsMargins(14, 12, 14, 12)
        pv.setSpacing(6)
        pv.addWidget(section("По ответам"))
        self.rows = QVBoxLayout()
        self.rows.setSpacing(6)
        pv.addLayout(self.rows)
        root.addWidget(per, 1)
        reset = HoldButton("Сбросить статистику (удерживать)")
        reset.held.connect(self._reset)
        root.addWidget(reset)
        self.reload()

    def _stat(self, caption):
        f = card()
        v = QVBoxLayout(f)
        v.setContentsMargins(16, 12, 16, 12)
        v.setSpacing(2)
        num = QLabel("0")
        num.setObjectName("statNum")
        cap = dim(caption)
        v.addWidget(num)
        v.addWidget(cap)
        f._num = num
        return f

    def reload(self):
        st = self.c.storage
        self.stat_today._num.setText(str(st.today_total()))
        self.stat_session._num.setText(str(self.c.session_count))
        self.stat_total._num.setText(str(st.all_total()))
        self.chart.set_data(st.day_series(14))
        while self.rows.count():
            item = self.rows.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        counts = st.reply_counts()
        names = {r.id: r.name for r in st.replies}
        mx = max(1, max(counts.values(), default=1))
        for rid, n in sorted(counts.items(), key=lambda kv: -kv[1]):
            row = QWidget()
            rl = QHBoxLayout(row)
            rl.setContentsMargins(0, 0, 0, 0)
            rl.setSpacing(10)
            name = ElidedLabel(names.get(rid, "(удалённый ответ)"))
            rl.addWidget(name, 1)
            bar = ReplyBar()
            bar.setRatio(n / mx)
            rl.addWidget(bar)
            cnt = QLabel(str(n))
            cnt.setObjectName("kbd")
            rl.addWidget(cnt)
            self.rows.addWidget(row)
        if not counts:
            self.rows.addWidget(dim("Пока нет отправленных ответов."))
        self.rows.addStretch(1)

    def _reset(self):
        self.c.storage.reset_stats()
        self.c.session_count = 0
        self.c.counter.refresh()
        self.reload()


class Stepper(QWidget):
    valueChanged = Signal(int)

    def __init__(self, lo, hi, value):
        super().__init__()
        self._lo, self._hi = lo, hi
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)
        self.minus = QPushButton("−")
        self.minus.setObjectName("mini")
        self.minus.setFixedWidth(32)
        self.lbl = QLabel(str(value))
        self.lbl.setAlignment(Qt.AlignCenter)
        self.lbl.setFixedWidth(30)
        self.plus = QPushButton("＋")
        self.plus.setObjectName("mini")
        self.plus.setFixedWidth(32)
        self.minus.clicked.connect(lambda: self.setValue(self.value() - 1))
        self.plus.clicked.connect(lambda: self.setValue(self.value() + 1))
        lay.addWidget(self.minus)
        lay.addWidget(self.lbl)
        lay.addWidget(self.plus)
        lay.addStretch(1)

    def value(self):
        return int(self.lbl.text())

    def setValue(self, v):
        v = max(self._lo, min(self._hi, v))
        self.lbl.setText(str(v))
        self.valueChanged.emit(v)


class SettingsPage(QWidget):
    def __init__(self, controller):
        super().__init__()
        self.c = controller
        self._loading = False
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)

        c1 = card()
        v = QVBoxLayout(c1)
        v.setContentsMargins(16, 14, 16, 14)
        v.setSpacing(8)
        v.addWidget(section("Админ и сервер"))
        f = QFormLayout()
        f.setSpacing(8)
        self.ed_admin = QLineEdit()
        self.ed_admin.textEdited.connect(self._dirty)
        f.addRow("Имя админа ({админ})", self.ed_admin)
        self.ed_server = QLineEdit()
        self.ed_server.textEdited.connect(self._dirty)
        f.addRow("Название сервера ({сервер})", self.ed_server)
        v.addLayout(f)
        root.addWidget(c1)

        c2 = card()
        v = QVBoxLayout(c2)
        v.setContentsMargins(16, 14, 16, 14)
        v.setSpacing(8)
        v.addWidget(section("Экран и ввод"))
        f = QFormLayout()
        f.setSpacing(8)
        self.ed_chat = QLineEdit()
        self.ed_chat.setMaxLength(6)
        self.ed_chat.textEdited.connect(self._dirty)
        f.addRow("Клавиша чата игры", self.ed_chat)
        v.addLayout(f)
        self.sl_detect, self.lb_detect = self._slider(150, 2000, 50, " мс")
        self.sl_detect.valueChanged.connect(self._dirty)
        v.addLayout(self._row("Частота проверки экрана", self.sl_detect, self.lb_detect))
        v.addWidget(dim("Панель ищется по всему экрану. Заголовок окна игры больше не нужен.", True))
        root.addWidget(c2)

        c3 = card()
        v = QVBoxLayout(c3)
        v.setContentsMargins(16, 14, 16, 14)
        v.setSpacing(8)
        v.addWidget(section("Панель оверлея"))
        self.sl_scale, self.lb_scale = self._slider(70, 160, 5, "×")
        self.sl_scale.valueChanged.connect(self._dirty)
        v.addLayout(self._row("Масштаб", self.sl_scale, self.lb_scale))
        self.sl_opacity, self.lb_opacity = self._slider(40, 100, 5, "%")
        self.sl_opacity.valueChanged.connect(self._dirty)
        v.addLayout(self._row("Непрозрачность", self.sl_opacity, self.lb_opacity))
        row = QHBoxLayout()
        row.addWidget(dim("Колонок ответов"))
        self.st_cols = Stepper(1, 4, 2)
        self.st_cols.valueChanged.connect(lambda _: self._dirty())
        row.addWidget(self.st_cols)
        row.addStretch(1)
        v.addLayout(row)
        self.chk_counter = Switch("Показывать счётчик поверх игры")
        self.chk_counter.toggled.connect(self._dirty)
        v.addWidget(self.chk_counter)
        f = QFormLayout()
        self.ed_counter_fmt = QLineEdit()
        self.ed_counter_fmt.textEdited.connect(self._dirty)
        f.addRow("Формат счётчика", self.ed_counter_fmt)
        v.addLayout(f)
        v.addWidget(dim("{today} — сегодня, {session} — смена, {total} — всего.", True))
        root.addWidget(c3)

        c4 = card()
        v = QVBoxLayout(c4)
        v.setContentsMargins(16, 14, 16, 14)
        v.setSpacing(8)
        v.addWidget(section("Горячие клавиши"))
        f = QFormLayout()
        f.setSpacing(8)
        self.hk_editor = HotkeyEdit("")
        self.hk_editor.changed.connect(lambda _: self._dirty())
        f.addRow("Редактор оверлея", self.hk_editor)
        self.hk_panel = HotkeyEdit("")
        self.hk_panel.changed.connect(lambda _: self._dirty())
        f.addRow("Показать/скрыть панель", self.hk_panel)
        self.hk_quick = HotkeyEdit("")
        self.hk_quick.changed.connect(lambda _: self._dirty())
        f.addRow("Быстрая строка", self.hk_quick)
        v.addLayout(f)
        root.addWidget(c4)

        c5 = card()
        v = QVBoxLayout(c5)
        v.setContentsMargins(16, 14, 16, 14)
        v.setSpacing(8)
        v.addWidget(section("Система и профиль"))
        self.chk_autostart = Switch("Запускать вместе с Windows")
        self.chk_autostart.toggled.connect(self._autostart)
        v.addWidget(self.chk_autostart)
        prof = QHBoxLayout()
        prof.setSpacing(6)
        b_exp = QPushButton("Экспорт профиля")
        b_exp.clicked.connect(self._export)
        b_imp = QPushButton("Импорт профиля")
        b_imp.clicked.connect(self._import)
        b_dir = QPushButton("Папка данных")
        b_dir.clicked.connect(lambda: os.startfile(str(self.c.storage.dir)))
        b_reset = HoldButton("Сброс всего")
        b_reset.held.connect(self._reset_all)
        for b in (b_exp, b_imp, b_dir, b_reset):
            prof.addWidget(b)
        v.addLayout(prof)
        self.lbl_status = dim("", True)
        v.addWidget(self.lbl_status)
        v.addWidget(dim("%s %s — самостоятельная реализация биндера для администрации. Идея и "
                        "публичное описание — Nova Binder (debumich). Память игры не читается: "
                        "панель находится по пикселям экрана, ввод выполняется средствами "
                        "Windows." % (APP_NAME, APP_VERSION), True))
        root.addWidget(c5)
        root.addStretch(1)
        self.reload()

    def _slider(self, lo, hi, step, suffix):
        s = QSlider(Qt.Horizontal)
        s.setRange(lo, hi)
        s.setSingleStep(step)
        s.setPageStep(step * 2)
        lbl = QLabel("")
        lbl.setObjectName("kbd")
        lbl.setFixedWidth(64)
        lbl.setAlignment(Qt.AlignCenter)
        s._suffix = suffix
        s.valueChanged.connect(lambda val, l=lbl, sc=s: l.setText(
            ("%d%s" % (val, sc._suffix)) if sc._suffix != "×" else ("%.2f×" % (val / 100))))
        return s, lbl

    def _row(self, caption, slider, lbl):
        row = QHBoxLayout()
        row.setSpacing(10)
        cap = dim(caption)
        cap.setFixedWidth(170)
        row.addWidget(cap)
        row.addWidget(slider, 1)
        row.addWidget(lbl)
        return row

    def reload(self):
        s = self.c.storage.settings
        self._loading = True
        self.ed_admin.setText(s.get("admin_name", ""))
        self.ed_server.setText(s.get("server_name", ""))
        self.ed_chat.setText(s.get("chat_key", "T"))
        self.sl_detect.setValue(int(s.get("detect_ms", 350)))
        self.sl_scale.setValue(round(float(s.get("panel_scale", 1.0)) * 100))
        self.sl_opacity.setValue(round(float(s.get("panel_opacity", 0.95)) * 100))
        self.st_cols.lbl.setText(str(int(s.get("panel_columns", 2))))
        self.chk_counter.setChecked(bool(s.get("counter_enabled", True)))
        self.ed_counter_fmt.setText(s.get("counter_format", ""))
        for w, key in ((self.hk_editor, "hotkey_editor"), (self.hk_panel, "hotkey_panel"),
                       (self.hk_quick, "hotkey_quick")):
            w._value = s.get(key, "")
            w.setText(w._value or "Не задано")
        self.chk_autostart.setChecked(bool(s.get("autostart", False)))
        self._loading = False
        fails = self.c.hotkey_failures
        admin = "" if winapi.is_admin() else "ВНИМАНИЕ: нет прав администратора — ввод в игру может блокироваться. "
        self.lbl_status.setText(admin + ("Хоткеи зарегистрированы без конфликтов." if not fails else
                                         "Конфликты хоткеев: " + "; ".join("%s (%s)" % (t, r)
                                                                          for _, t, r in fails)))

    def _dirty(self):
        if self._loading:
            return
        s = self.c.storage.settings
        s["admin_name"] = self.ed_admin.text()
        s["server_name"] = self.ed_server.text()
        s["chat_key"] = self.ed_chat.text().upper() or "T"
        s["detect_ms"] = self.sl_detect.value()
        s["panel_scale"] = self.sl_scale.value() / 100
        s["panel_opacity"] = self.sl_opacity.value() / 100
        s["panel_columns"] = self.st_cols.value()
        s["counter_enabled"] = self.chk_counter.isChecked()
        s["counter_format"] = self.ed_counter_fmt.text()
        s["hotkey_editor"] = self.hk_editor.value()
        s["hotkey_panel"] = self.hk_panel.value()
        s["hotkey_quick"] = self.hk_quick.value()
        self.c.storage.save()
        self.c.refresh_all()
        self.reload()

    def _autostart(self, checked):
        if self._loading:
            return
        try:
            self.c.storage.set_autostart(checked)
            self.c.storage.settings["autostart"] = checked
            self.c.storage.save()
        except OSError as e:
            QMessageBox.warning(self, APP_NAME, "Не удалось изменить автозапуск: %s" % e)

    def _export(self):
        path, _ = QFileDialog.getSaveFileName(self, "Экспорт профиля", "nova-profile.zip",
                                              "Zip (*.zip)")
        if path:
            path = self.c.storage.export_profile(path)
            QMessageBox.information(self, APP_NAME, "Профиль сохранён:\n" + path)

    def _import(self):
        path, _ = QFileDialog.getOpenFileName(self, "Импорт профиля", "", "Zip/JSON (*.zip *.json)")
        if not path:
            return
        if QMessageBox.question(self, APP_NAME,
                                "Импорт заменит текущие ответы и настройки. Продолжить?") \
                != QMessageBox.Yes:
            return
        try:
            self.c.storage.import_profile(path)
        except (ProfileError, OSError, ValueError) as e:
            QMessageBox.warning(self, APP_NAME, "Импорт не удался: %s" % e)
            return
        self.c.refresh_all()
        if self.c.main_window:
            self.c.main_window.reload_all()

    def _reset_all(self):
        self.c.storage.reset_profile()
        self.c.refresh_all()
        if self.c.main_window:
            self.c.main_window.reload_all()


class MainWindow(QMainWindow):
    PAGES = [("replies", "▦  Ответы"), ("panel", "◉  Панель"),
             ("commands", "⌘  Команды"), ("stats", "◔  Статистика"), ("settings", "⚙  Настройки")]

    def __init__(self, controller):
        super().__init__()
        self.c = controller
        self.setWindowTitle(APP_NAME + " — настройки")
        self.setWindowIcon(controller.icon)
        self.resize(1180, 760)
        self.setMinimumSize(980, 620)
        self.setStyleSheet(THEME)
        self.setFont(QFont("Segoe UI", 10))
        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(12)

        side = QFrame()
        side.setObjectName("sidebar")
        side.setFixedWidth(230)
        sv = QVBoxLayout(side)
        sv.setContentsMargins(12, 14, 12, 14)
        sv.setSpacing(10)
        logo = QHBoxLayout()
        logo.setSpacing(10)
        mark = QLabel("N")
        mark.setObjectName("logo")
        mark.setFixedSize(32, 32)
        mark.setAlignment(Qt.AlignCenter)
        logo.addWidget(mark)
        names = QVBoxLayout()
        names.setSpacing(0)
        t = QLabel(APP_NAME)
        t.setStyleSheet("font-weight:700; font-size:14px;")
        ver = dim("v" + APP_VERSION)
        names.addWidget(t)
        names.addWidget(ver)
        logo.addLayout(names)
        logo.addStretch(1)
        sv.addLayout(logo)
        self.nav = {}
        grp = QButtonGroup(self)
        grp.setExclusive(True)
        for key, title in self.PAGES:
            b = QPushButton(title)
            b.setObjectName("nav")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, k=key: self.goto(k))
            grp.addButton(b)
            self.nav[key] = b
            sv.addWidget(b)
        sv.addStretch(1)
        sv.addWidget(dim("Панель появляется сама,\nкогда открыт репорт.", True))
        root.addWidget(side)

        self.stack = QStackedWidget()
        self.pages = {
            "replies": RepliesPage(controller),
            "panel": _scroll(PanelPage(controller)),
            "commands": CommandsPage(controller),
            "stats": _scroll(StatsPage(controller)),
            "settings": _scroll(SettingsPage(controller)),
        }
        for key, _ in self.PAGES:
            self.stack.addWidget(self.pages[key])
        root.addWidget(self.stack, 1)
        self.nav["replies"].setChecked(True)
        self.stack.setCurrentIndex(0)

        self.toast = QLabel("", self)
        self.toast.setObjectName("toast")
        self.toast.hide()
        self._toast_timer = QTimer(self)
        self._toast_timer.setSingleShot(True)
        self._toast_timer.setInterval(3500)
        self._toast_timer.timeout.connect(self.toast.hide)
        controller.notification.connect(self._show_toast)
        self.statusBar().showMessage("Готово. Панель появляется, когда на экране найдена жёлтая кнопка «Закрыть обращение».")

    def _show_toast(self, text):
        self.toast.setText(text)
        self.toast.adjustSize()
        self._place_toast()
        self.toast.show()
        self.toast.raise_()
        self._toast_timer.start()

    def _place_toast(self):
        self.toast.move(self.width() - self.toast.width() - 24,
                        self.height() - self.toast.height() - 40)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.toast.isVisible():
            self._place_toast()

    def _page_widget(self, key):
        w = self.pages[key]
        return w.widget() if isinstance(w, QScrollArea) else w

    def goto(self, key):
        for i, (k, _) in enumerate(self.PAGES):
            if k == key:
                self.nav[key].setChecked(True)
                self.stack.setCurrentIndex(i)
                self.reload_page(key)
                return

    def reload_page(self, key):
        w = self._page_widget(key)
        if hasattr(w, "reload"):
            w.reload()

    def reload_all(self):
        for key, _ in self.PAGES:
            self.reload_page(key)

    def closeEvent(self, event):
        if self.c._quitting:
            event.accept()
        else:
            event.ignore()
            self.hide()
            self.c.notification.emit("Настройки скрыты в трей. Выход — через меню значка.")