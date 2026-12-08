"""Оверлеи поверх игры: панель ответов, счётчик, панель редактора, быстрый ввод."""
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtWidgets import (QWidget, QFrame, QLabel, QPushButton, QGridLayout,
                               QHBoxLayout, QVBoxLayout, QLineEdit, QDialog,
                               QCheckBox, QListWidget, QListWidgetItem)

from . import winapi
from .models import render_text

CARD_STYLE = """
QFrame#card {{
    background: rgba(23, 24, 28, 235);
    border: 1px solid {border};
    border-radius: 10px;
}}
QLabel {{ color: #e8e8ea; background: transparent; border: none; }}
QLabel#hdr {{ color: #9a9ca6; font-size: {small}px; font-weight: 600; }}
QPushButton {{
    background: #262830; color: #e8e8ea; border: 1px solid #33363f;
    border-radius: 6px; padding: {pad}px {padx}px; font-size: {font}px; text-align: left;
}}
QPushButton:hover {{ background: #32353f; border-color: #f5c518; }}
QPushButton:pressed {{ background: #f5c518; color: #17181c; }}
QPushButton#mini {{ padding: {minipad}px {padx}px; font-size: {small}px; text-align: center; }}
QPushButton#icon {{ background: transparent; border: none; color: #9a9ca6;
    font-size: {font}px; padding: 0px 4px; }}
QPushButton#icon:hover {{ color: #f5c518; }}
"""


BROWSER_STYLE = """
QDialog { background: #17181c; }
QLabel { color: #e8e8ea; background: transparent; }
QLabel#title { font-size: 16px; font-weight: 700; }
QLabel#hint { color: #9a9ca6; font-size: 11px; }
QLineEdit {
    background: #262830; color: #e8e8ea; border: 1px solid #33363f;
    border-radius: 8px; padding: 8px 10px; font-size: 13px;
}
QLineEdit:focus { border-color: #f5c518; }
QCheckBox { color: #b9bbc4; font-size: 11px; spacing: 6px; }
QCheckBox::indicator { width: 15px; height: 15px; }
QListWidget {
    background: #1c1e23; border: 1px solid #2c2e36; border-radius: 8px;
    outline: none; padding: 4px;
}
QListWidget::item {
    color: #e8e8ea; border-bottom: 1px solid #24262d;
    padding: 8px 10px;
}
QListWidget::item:selected {
    background: #2a2d35; border-left: 2px solid #f5c518;
}
QListWidget::item:hover { background: #23262d; }
QPushButton {
    background: #262830; color: #e8e8ea; border: 1px solid #33363f;
    border-radius: 8px; padding: 7px 14px; font-size: 12px;
}
QPushButton:hover { border-color: #f5c518; }
QPushButton#send { background: #f5c518; color: #17181c; border: none; font-weight: 600; }
QPushButton#send:disabled { background: #3a3d45; color: #82858e; }
"""


def clear_layout(layout):
    while layout.count():
        item = layout.takeAt(0)
        w = item.widget()
        if w is not None:
            w.setParent(None)
            w.deleteLater()
        elif item.layout() is not None:
            clear_layout(item.layout())


class _DraggableOverlay(QWidget):
    """Базовое окно оверлея: без рамки, поверх всех, не забирает фокус;
    в режиме редактора перетаскивается мышью."""

    def __init__(self, controller, pos_kind):
        super().__init__(None)
        self.controller = controller
        self.pos_kind = pos_kind
        self._drag = None
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WA_TranslucentBackground, True)

    def set_editor_mode(self, active):
        self.setCursor(Qt.SizeAllCursor if active else Qt.ArrowCursor)
        if active:
            self.raise_()

    def showEvent(self, event):
        super().showEvent(event)
        winapi.make_no_activate(int(self.winId()))
        self.set_editor_mode(self.controller.editor_active)

    def mousePressEvent(self, event):
        if self.controller.editor_active and event.button() == Qt.LeftButton:
            self._drag = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event):
        if self._drag is not None:
            self.move(event.globalPosition().toPoint() - self._drag)
            event.accept()

    def mouseReleaseEvent(self, event):
        if self._drag is not None:
            self._drag = None
            self.controller.save_widget_pos(self.pos_kind, self.pos())
            event.accept()


class _DragHandle(QLabel):
    """Отдельный «⠿» в заголовке: за него панель удобно тянуть в редакторе."""

    def __init__(self, window):
        super().__init__("⠿")
        self.owner = window
        self._drag = None
        self.setObjectName("hdr")
        self.setToolTip("Перетащить панель")
        self.setCursor(Qt.OpenHandCursor)

    def mousePressEvent(self, event):
        if self.owner.controller.editor_active and event.button() == Qt.LeftButton:
            self._drag = event.globalPosition().toPoint() - self.owner.frameGeometry().topLeft()
            self.setCursor(Qt.ClosedHandCursor)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag is not None:
            self.owner.move(event.globalPosition().toPoint() - self._drag)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self._drag is not None:
            self._drag = None
            self.setCursor(Qt.OpenHandCursor)
            self.owner.controller.save_widget_pos(self.owner.pos_kind, self.owner.pos())
            event.accept()
            return
        super().mouseReleaseEvent(event)


class OverlayPanel(_DraggableOverlay):
    def __init__(self, controller):
        super().__init__(controller, "panel_pos")
        self.card = QFrame(self)
        self.card.setObjectName("card")
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.addWidget(self.card)
        self.vbox = QVBoxLayout(self.card)
        self.vbox.setContentsMargins(10, 8, 10, 10)
        self.vbox.setSpacing(6)

        hdr = QHBoxLayout()
        self.handle = _DragHandle(self)
        hdr.addWidget(self.handle)
        self.title = QLabel("Ответы")
        self.title.setObjectName("hdr")
        hdr.addWidget(self.title)
        hdr.addStretch(1)
        self.btn_gear = QPushButton("⚙")
        self.btn_gear.setObjectName("icon")
        self.btn_gear.setToolTip("Настройки")
        self.btn_gear.clicked.connect(lambda: controller.show_settings())
        self.btn_hide = QPushButton("✕")
        self.btn_hide.setObjectName("icon")
        self.btn_hide.setToolTip("Скрыть панель (Ctrl+F8)")
        self.btn_hide.clicked.connect(controller.toggle_panel_visibility)
        hdr.addWidget(self.btn_gear)
        hdr.addWidget(self.btn_hide)
        self.vbox.addLayout(hdr)

        self.replies_grid = QGridLayout()
        self.replies_grid.setSpacing(4)
        self.vbox.addLayout(self.replies_grid)

        self.btn_all = QPushButton("Все ответы…")
        self.btn_all.setObjectName("mini")
        self.btn_all.setToolTip("Скрытые ответы и поиск по всем ответам")
        self.btn_all.clicked.connect(controller.show_replies_browser)
        self.vbox.addWidget(self.btn_all)

        self.apply_style()
        self.rebuild()

    def apply_style(self):
        s = self.controller.storage.settings
        scale = float(s.get("panel_scale", 1.0))
        self.setStyleSheet(CARD_STYLE.format(
            border="#f5c518" if self.controller.editor_active else "#2c2e36",
            font=round(12 * scale), small=round(10 * scale),
            pad=round(5 * scale), padx=round(8 * scale), minipad=round(3 * scale)))
        self.setWindowOpacity(max(0.4, min(1.0, float(s.get("panel_opacity", 0.95)))))
        self.setFixedWidth(round(320 * scale))

    def set_editor_mode(self, active):
        super().set_editor_mode(active)
        self.title.setText("Ответы — перетащите" if active else "Ответы")
        self.apply_style()

    def rebuild(self):
        clear_layout(self.replies_grid)
        st = self.controller.storage
        cols = max(1, int(st.settings.get("panel_columns", 2)))
        row = col = 0
        hidden = 0
        for r in st.replies:
            if not r.on_panel:
                hidden += 1
                continue
            b = QPushButton(r.name)
            tip = render_text(r.text, st.settings)
            extras = []
            if r.hotkey:
                extras.append("Хоткей: " + r.hotkey)
            if r.abbr:
                extras.append("Сокращение: " + r.abbr)
            b.setToolTip(tip + ("\n" + "\n".join(extras) if extras else ""))
            b.clicked.connect(lambda _=False, rid=r.id: self.controller.trigger_reply(rid))
            self.replies_grid.addWidget(b, row, col)
            col += 1
            if col >= cols:
                col = 0
                row += 1
        self.btn_all.setText("Все ответы… (%d)" % hidden if hidden else "Все ответы…")
        self.adjustSize()


class RepliesBrowser(QDialog):
    """Окно «Все ответы»: скрытые с панели ответы + поиск по названию,
    тексту и сокращению. Enter / двойной клик — отправить выбранный."""

    def __init__(self, controller):
        super().__init__(None)
        self.controller = controller
        self.setWindowTitle("Все ответы")
        self.setWindowFlags(Qt.Tool | Qt.WindowStaysOnTopHint | Qt.WindowCloseButtonHint)
        self.setAttribute(Qt.WA_QuitOnClose, False)
        self.setMinimumSize(520, 560)
        self.resize(560, 680)
        self.setStyleSheet(BROWSER_STYLE)

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(8)

        title = QLabel("Все ответы")
        title.setObjectName("title")
        root.addWidget(title)
        hint = QLabel("Поиск идёт по названию, тексту и сокращению. "
                      "Enter или двойной клик — отправить выбранный ответ.")
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        root.addWidget(hint)

        self.search = QLineEdit()
        self.search.setPlaceholderText("Поиск по ответам…")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(lambda _: self.refresh())
        self.search.returnPressed.connect(self._send_current)
        root.addWidget(self.search)

        self.chk_all = QCheckBox("Показывать и ответы, которые уже есть на панели")
        self.chk_all.toggled.connect(lambda _: self.refresh())
        root.addWidget(self.chk_all)

        self.list = QListWidget()
        self.list.setWordWrap(True)
        self.list.itemDoubleClicked.connect(self._send_item)
        self.list.currentItemChanged.connect(lambda *_: self._update_send())
        root.addWidget(self.list, 1)

        bottom = QHBoxLayout()
        bottom.setSpacing(8)
        self.lbl_count = QLabel("")
        self.lbl_count.setObjectName("hint")
        bottom.addWidget(self.lbl_count)
        bottom.addStretch(1)
        btn_close = QPushButton("Закрыть")
        btn_close.clicked.connect(self.hide)
        bottom.addWidget(btn_close)
        self.btn_send = QPushButton("Отправить")
        self.btn_send.setObjectName("send")
        self.btn_send.clicked.connect(self._send_current)
        bottom.addWidget(self.btn_send)
        root.addLayout(bottom)

    def refresh(self):
        q = self.search.text().strip().lower()
        replies = self.controller.storage.replies
        hidden = sum(1 for r in replies if not r.on_panel)
        rows = []
        for r in replies:
            if r.on_panel and not self.chk_all.isChecked():
                continue
            haystack = (r.name + " " + r.text + " " + r.abbr).lower()
            if q and q not in haystack:
                continue
            rows.append(r)

        self.list.clear()
        for r in rows:
            preview = " ".join(r.text.split())
            if len(preview) > 110:
                preview = preview[:107] + "…"
            item = QListWidgetItem(r.name + ("\n" + preview if preview else ""))
            item.setData(Qt.UserRole, r.id)
            item.setSizeHint(QSize(0, 56))
            item.setToolTip(r.text + (("\nСокращение: " + r.abbr) if r.abbr else ""))
            self.list.addItem(item)
        if self.list.count():
            self.list.setCurrentRow(0)
        self.lbl_count.setText("Найдено: %d · скрыто всего: %d" % (len(rows), hidden))
        self._update_send()

    def _update_send(self):
        self.btn_send.setEnabled(self.list.currentItem() is not None)

    def _send_item(self, item):
        if item is None:
            return
        rid = item.data(Qt.UserRole)
        self.hide()
        self.controller.trigger_reply(rid)

    def _send_current(self):
        self._send_item(self.list.currentItem())

    def popup(self, rect=None):
        self.refresh()
        if rect:
            x, y, w, h = rect
            nx = x + 36
            ny = y + 90
            nx = max(x + 12, min(nx, x + w - self.width() - 12))
            ny = max(y + 12, min(ny, y + h - self.height() - 12))
            self.move(round(nx), round(ny))
        self.show()
        self.raise_()
        self.activateWindow()
        self.search.setFocus()
        self.search.selectAll()


class CounterWidget(_DraggableOverlay):
    def __init__(self, controller):
        super().__init__(controller, "counter_pos")
        self.label = QLabel(self)
        # Счётчик перетаскивается за любую точку: метка не должна перехватывать мышь.
        self.label.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.label.setStyleSheet(
            "background: rgba(23,24,28,220); color: #f5c518; border: 1px solid #2c2e36;"
            "border-radius: 8px; padding: 4px 10px; font-size: 12px; font-weight: 600;")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.label)
        self.refresh()

    def refresh(self):
        st = self.controller.storage
        fmt = st.settings.get("counter_format", "Сегодня: {today}")
        self.label.setText(fmt.replace("{today}", str(st.today_total()))
                           .replace("{session}", str(self.controller.session_count))
                           .replace("{total}", str(st.all_total())))
        self.adjustSize()

    def set_editor_mode(self, active):
        super().set_editor_mode(active)
        border = "#f5c518" if active else "#2c2e36"
        self.label.setStyleSheet(
            "background: rgba(23,24,28,220); color: #f5c518; border: 1px solid %s;" % border +
            "border-radius: 8px; padding: 4px 10px; font-size: 12px; font-weight: 600;")


class EditorBar(QWidget):
    """Маленькая панель управления редактором. Не закрывает экран и не мешает
    перетаскивать оверлеи."""

    def __init__(self, controller):
        super().__init__(None)
        self.controller = controller
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        card = QFrame(self)
        card.setObjectName("card")
        card.setStyleSheet(
            "QFrame#card { background: rgba(23,24,28,245); border: 1px solid #f5c518;"
            "border-radius: 10px; }")
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.addWidget(card)
        lay = QHBoxLayout(card)
        lay.setContentsMargins(12, 8, 12, 8)
        lay.setSpacing(12)
        lbl = QLabel("Редактор: тяните панель за «⠿» или за фон, счётчик — за фон.")
        lbl.setStyleSheet("color:#e8e8ea; font-size:12px;")
        lay.addWidget(lbl)
        btn = QPushButton("Готово (Ctrl+F7)")
        btn.setStyleSheet("background:#f5c518; color:#17181c; border-radius:6px;"
                          "padding:5px 10px; font-size:12px; font-weight:600;")
        btn.clicked.connect(controller.toggle_editor)
        lay.addWidget(btn)
        self.adjustSize()

    def place(self, rect):
        x, y, w, _ = rect
        self.adjustSize()
        self.move(round(x + w / 2 - self.width() / 2), round(y + 16))


class QuickBar(QWidget):
    """Быстрый вызов ответа по сокращению (Ctrl+Space): gg → ответ."""
    submitted = Signal(str)

    def __init__(self, controller):
        super().__init__(None)
        self.controller = controller
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        card = QFrame(self)
        card.setObjectName("card")
        card.setStyleSheet("QFrame#card { background: rgba(23,24,28,240);"
                           "border: 1px solid #f5c518; border-radius: 10px; }")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(card)
        inner = QVBoxLayout(card)
        inner.setContentsMargins(10, 8, 10, 8)
        hint = QLabel("Сокращение или название ответа · Enter — выполнить · Esc — закрыть")
        hint.setStyleSheet("color:#9a9ca6; font-size:10px;")
        inner.addWidget(hint)
        self.edit = QLineEdit()
        self.edit.setPlaceholderText("например, gg")
        self.edit.setStyleSheet("background:#262830; color:#e8e8ea; border:1px solid #33363f;"
                                "border-radius:6px; padding:5px 8px; font-size:13px;")
        self.edit.returnPressed.connect(self._submit)
        inner.addWidget(self.edit)
        self.setFixedWidth(360)

    def _submit(self):
        text = self.edit.text().strip()
        self.hide()
        if text:
            self.submitted.emit(text)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.hide()
        else:
            super().keyPressEvent(event)

    def popup(self, logical_rect):
        self.edit.clear()
        self.adjustSize()
        if logical_rect:
            x, y, w, _ = logical_rect
            self.move(round(x + w / 2 - self.width() / 2), round(y + 60))
        self.show()
        self.raise_()
        self.activateWindow()
        self.edit.setFocus()