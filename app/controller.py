"""Склейка: детект панели по экрану → оверлей, ответы → клики, хоткеи, трей."""
from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import (QAction, QIcon, QPixmap, QPainter, QColor, QFont,
                           QGuiApplication)
from PySide6.QtWidgets import QSystemTrayIcon, QMenu

from . import winapi, APP_NAME
from .storage import Storage
from .engine import Detector, Executor, HotkeyManager
from .overlay import (OverlayPanel, CounterWidget, EditorBar, QuickBar,
                       RepliesBrowser)
from .models import render_text


def make_icon():
    pm = QPixmap(64, 64)
    pm.fill(QColor(0, 0, 0, 0))
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(QColor("#f5c518"))
    p.setPen(QColor("#17181c"))
    p.drawRoundedRect(2, 2, 60, 60, 14, 14)
    p.setFont(QFont("Arial", 34, QFont.Bold))
    p.drawText(pm.rect(), 0x84, "N")
    p.end()
    return QIcon(pm)


def phys_to_logical(x, y):
    for s in QGuiApplication.screens():
        g = s.geometry()
        d = s.devicePixelRatio()
        px, py, pw, ph = g.x() * d, g.y() * d, g.width() * d, g.height() * d
        if px <= x < px + pw and py <= y < py + ph:
            return g.x() + (x - px) / d, g.y() + (y - py) / d, d
    s = QGuiApplication.primaryScreen()
    d = s.devicePixelRatio()
    return x / d, y / d, d


class Controller(QObject):
    notification = Signal(str)

    def __init__(self, app):
        super().__init__()
        self.app = app
        self.storage = Storage()
        self.session_count = 0
        self.editor_active = False
        self.panel_hidden_by_user = False
        self.panel_forced = False          # показана вручную без открытого репорта
        self.hotkey_failures = []
        self.main_window = None
        self._editor = None
        self._replies_browser = None
        self._pending_stats = None
        self._quitting = False

        self.detector = Detector(self.storage)
        self.executor = Executor()
        self.hotkeys = HotkeyManager()
        app.installNativeEventFilter(self.hotkeys.filter)

        self.panel = OverlayPanel(self)
        self.counter = CounterWidget(self)
        self.quick = QuickBar(self)
        self.quick.submitted.connect(self.quick_trigger)

        self.detector.report_changed.connect(self.on_report)
        self.executor.finished.connect(self.on_exec_finished)
        self.hotkeys.triggered.connect(self.on_hotkey)

        self.icon = make_icon()
        self.tray = QSystemTrayIcon(self.icon, app)
        menu = QMenu()
        a1 = QAction("Настройки", menu)
        a1.triggered.connect(lambda: self.show_settings())
        a2 = QAction("Показать/скрыть панель (Ctrl+F8)", menu)
        a2.triggered.connect(self.toggle_panel_visibility)
        a3 = QAction("Редактор оверлея (Ctrl+F7)", menu)
        a3.triggered.connect(self.toggle_editor)
        a_all = QAction("Все ответы и поиск…", menu)
        a_all.triggered.connect(self.show_replies_browser)
        a_about = QAction("О программе", menu)
        a_about.triggered.connect(lambda: self.show_settings("about"))
        a4 = QAction("Проверить панель сейчас", menu)
        a4.triggered.connect(self.check_panel)
        a5 = QAction("Выход", menu)
        a5.triggered.connect(self.quit)
        menu.addAction(a1)
        menu.addAction(a2)
        menu.addAction(a3)
        menu.addAction(a_all)
        menu.addAction(a4)
        menu.addSeparator()
        menu.addAction(a_about)
        menu.addSeparator()
        menu.addAction(a5)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(
            lambda r: self.show_settings() if r == QSystemTrayIcon.DoubleClick else None)
        self.notification.connect(lambda t: self.tray.showMessage(APP_NAME, t, self.icon, 4000))
        self.tray.setToolTip(APP_NAME)
        self.tray.show()

        self.refresh_hotkeys()
        self.detector.start()
        if not winapi.is_admin():
            self.notification.emit("Нет прав администратора — ввод в игру может блокироваться.")

    # ---------- геометрия ----------
    def game_logical_rect(self):
        r = self.detector.current_rect()
        if not r:
            return None
        lx, ly, dpr = phys_to_logical(r[0], r[1])
        return lx, ly, r[2] / dpr, r[3] / dpr

    def _fallback_rect(self):
        g = QGuiApplication.primaryScreen().availableGeometry()
        return g.x(), g.y(), g.width(), g.height()

    def place_widget(self, widget, pos_dict):
        rect = self.game_logical_rect() or self._fallback_rect()
        x, y, w, h = rect
        widget.move(round(x + float(pos_dict.get("fx", 0.5)) * w),
                    round(y + float(pos_dict.get("fy", 0.02)) * h))

    def place_overlays(self):
        s = self.storage.settings
        self.place_widget(self.panel, s["panel_pos"])
        self.place_widget(self.counter, s["counter_pos"])

    def save_widget_pos(self, kind, pos):
        rect = self.game_logical_rect() or self._fallback_rect()
        x, y, w, h = rect
        fx = min(0.98, max(0.0, (pos.x() - x) / max(w, 1)))
        fy = min(0.98, max(0.0, (pos.y() - y) / max(h, 1)))
        self.storage.settings[kind] = {"fx": round(fx, 4), "fy": round(fy, 4)}
        self.storage.save()

    def save_browser_pos(self, pos):
        rect = self.game_logical_rect() or self._fallback_rect()
        x, y, w, h = rect
        fx = min(0.98, max(0.0, (pos.x() - x) / max(w, 1)))
        fy = min(0.98, max(0.0, (pos.y() - y) / max(h, 1)))
        self.storage.settings["browser_pos"] = {"fx": round(fx, 4), "fy": round(fy, 4)}
        self.storage.save()

    # ---------- показ/скрытие ----------
    def _show_panel(self):
        self.place_overlays()
        self.panel.show()
        self.panel.raise_()
        if self.storage.settings.get("counter_enabled", True):
            self.counter.refresh()
            self.counter.show()
            self.counter.raise_()

    def _hide_panel(self):
        self.panel.hide()
        self.counter.hide()
        if self._replies_browser is not None:
            self._replies_browser.hide()

    def on_report(self, opened):
        self.tray.setToolTip(APP_NAME + (" — репорт открыт" if opened else " — ожидание репорта"))
        if opened:
            self.panel_hidden_by_user = False
            self.panel_forced = False
            self._show_panel()
            if self.editor_active and self._editor:
                self._editor.place(self.game_logical_rect() or self._fallback_rect())
                self._editor.show()
                self._editor.raise_()
        else:
            self.quick.hide()
            if not self.editor_active and not self.panel_forced:
                self._hide_panel()

    def toggle_panel_visibility(self):
        if self.panel.isVisible():
            self.panel_forced = False
            self.panel_hidden_by_user = True
            self._hide_panel()
            self.notification.emit("Панель скрыта. Ctrl+F8 — показать снова.")
        else:
            self.panel_hidden_by_user = False
            self.panel_forced = not self.detector.state()
            self._show_panel()
            if self.panel_forced:
                self.notification.emit("Панель показана вручную. Ctrl+F8 — скрыть.")
            else:
                self.notification.emit("Панель показана.")

    def check_panel(self):
        geo = self.detector.check_now()
        if geo is None:
            self.notification.emit("Панель не найдена. Откройте обращение в игре или браузере.")
        else:
            x, y, w, h = geo.box
            self.notification.emit(
                "Панель найдена: якорь %d×%d в (%d, %d), монитор %d×%d." %
                (w, h, x, y, geo.monitor[2], geo.monitor[3]))

    def toggle_editor(self):
        if self.editor_active:
            self.editor_active = False
            if self._editor:
                self._editor.hide()
                self._editor.deleteLater()
                self._editor = None
            self.panel.set_editor_mode(False)
            self.counter.set_editor_mode(False)
            self.storage.save()
            self.on_report(self.detector.state())
            self.notification.emit("Редактор закрыт, положение сохранено.")
        else:
            self.editor_active = True
            self.place_overlays()
            self.panel.show()
            self.panel.raise_()
            self.panel.set_editor_mode(True)
            self.counter.refresh()
            self.counter.show()
            self.counter.raise_()
            self.counter.set_editor_mode(True)
            self._editor = EditorBar(self)
            self._editor.place(self.game_logical_rect() or self._fallback_rect())
            self._editor.show()
            self._editor.raise_()
            self.notification.emit("Редактор: перетащите панель или счётчик мышью. Ctrl+F7 — выйти.")

    # ---------- выполнение ----------
    def trigger_reply(self, reply_id, test=False):
        reply = next((r for r in self.storage.replies if r.id == reply_id), None)
        if reply is None:
            return
        if self.executor.running():
            self.notification.emit("Предыдущее действие ещё выполняется.")
            return
        text = render_text(reply.text, self.storage.settings)
        # Клик в поле ввода обязателен: без него игра не получает фокус ввода,
        # и текст уходит в никуда. Вставляем всю строку через буфер обмена,
        # чтобы длинный ответ появлялся сразу, а не печатался по буквам.
        steps = [("click", "input"), ("sleep", 0.18), ("paste", text)]
        if reply.send_now:
            # Enter надёжнее клика по кнопке «Ответить»: не зависит от раскладки
            # панели и одновременно гарантирует реальную отправку сообщения.
            steps += [("sleep", 0.22), ("key", winapi.VK_RETURN)]
        self._pending_stats = None if test else (reply.id if reply.count_stats else None)
        if not self.executor.run_plan(steps):
            self.notification.emit("Исполнитель занят.")

    def run_command(self, rendered):
        if self.executor.running():
            self.notification.emit("Предыдущее действие ещё выполняется.")
            return
        vk = winapi.vk_from_name(self.storage.settings.get("chat_key", "T"))
        if vk is None:
            self.notification.emit("Неверная клавиша чата в настройках.")
            return
        hwnd = self.detector.game_hwnd()
        if not hwnd:
            self.notification.emit("Не вижу окно игры. Откройте обращение или переключитесь в игру.")
            return
        winapi.set_foreground(hwnd)
        self._pending_stats = None
        self.executor.run_plan(
            [("key", vk), ("sleep", 0.12), ("paste", rendered),
             ("sleep", 0.08), ("key", winapi.VK_RETURN)])

    def on_exec_finished(self, ok, msg):
        if ok:
            if self._pending_stats:
                self.storage.record_reply(self._pending_stats)
                self.session_count += 1
                self.counter.refresh()
                if self.main_window:
                    self.main_window.reload_page("stats")
        else:
            self.notification.emit("Ошибка выполнения: " + msg)
        self._pending_stats = None

    def quick_trigger(self, text):
        t = text.lower()
        for r in self.storage.replies:
            if r.abbr and r.abbr.lower() == t:
                self.trigger_reply(r.id)
                return
        for r in self.storage.replies:
            if r.name.lower().startswith(t):
                self.trigger_reply(r.id)
                return
        self.notification.emit("Ответ с сокращением «%s» не найден." % text)

    # ---------- хоткеи ----------
    def refresh_hotkeys(self):
        s = self.storage.settings
        bindings = [("editor", s.get("hotkey_editor", "")),
                    ("panel", s.get("hotkey_panel", "")),
                    ("quick", s.get("hotkey_quick", ""))]
        for r in self.storage.replies:
            if r.hotkey:
                bindings.append(("reply:" + r.id, r.hotkey))
        self.hotkey_failures = self.hotkeys.register_all(bindings)
        for name, text, reason in self.hotkey_failures:
            self.notification.emit("Хоткей %s (%s): %s" % (text, name, reason))

    def on_hotkey(self, name):
        if name == "editor":
            self.toggle_editor()
        elif name == "panel":
            self.toggle_panel_visibility()
        elif name == "quick":
            self.quick.popup(self.game_logical_rect())
        elif name.startswith("reply:"):
            self.trigger_reply(name.split(":", 1)[1])

    # ---------- общее ----------
    def refresh_all(self):
        self.panel.apply_style()
        self.panel.rebuild()
        self.counter.refresh()
        if self._replies_browser is not None:
            self._replies_browser.apply_style()
        self.refresh_hotkeys()
        self.detector.restart_interval()
        self.place_overlays()
        if self.editor_active and self._editor:
            self._editor.place(self.game_logical_rect() or self._fallback_rect())
            self._editor.raise_()
        if self._replies_browser is not None and self._replies_browser.isVisible():
            self._replies_browser.refresh()
        if self.main_window:
            self.main_window.statusBar().showMessage(
                "Хоткеи: " + ("без конфликтов" if not self.hotkey_failures
                              else "есть конфликты (%d)" % len(self.hotkey_failures)), 5000)

    def show_replies_browser(self):
        if self._replies_browser is None:
            self._replies_browser = RepliesBrowser(self)
        self._replies_browser.popup(self.game_logical_rect())

    def show_settings(self, page=None):
        from .ui import MainWindow
        if self.main_window is None:
            self.main_window = MainWindow(self)
        if page:
            self.main_window.goto(page)
        self.main_window.show()
        self.main_window.raise_()
        self.main_window.activateWindow()

    def quit(self):
        self._quitting = True
        self.shutdown()
        self.app.quit()

    def shutdown(self):
        self.detector.enabled = False
        self.detector.stop()
        self.executor.stop()
        self.hotkeys.unregister_all()
        self.storage.save()
        self.storage.save_stats()
        self.tray.hide()
