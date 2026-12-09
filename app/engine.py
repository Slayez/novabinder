"""Детект админ-панели по экрану, исполнитель кликов и глобальные хоткеи.

Ни OCR, ни заголовок окна игры не используются. Каждый кадр ищется жёлтая
кнопка «Закрыть обращение», а все точки нажатий вычисляются от неё.
"""
import threading
import time

import mss
import numpy as np
from PySide6.QtCore import QThread, QObject, Signal, QAbstractNativeEventFilter

from . import winapi
from .panel import OFFSETS, PanelGeometry, find_close_box, infer_layout


def capture_panel(sct=None, full=False):
    """Снимок каждого монитора и поиск панели.

    Обычный режим смотрит только правую-нижнюю часть — там панель у игры на
    весь экран. Если там пусто, детектор периодически включает full=True и
    проверяет монитор целиком: это спасает оконный режим и нестандартное
    положение окна. Заголовок окна и фокус не используются.
    """
    own = sct is None
    if own:
        sct = mss.mss()
    try:
        best = None
        for mon in sct.monitors[1:]:
            if full:
                x, y, w, h = mon["left"], mon["top"], mon["width"], mon["height"]
            else:
                x = mon["left"] + int(mon["width"] * 0.38)
                y = mon["top"] + int(mon["height"] * 0.34)
                w = mon["width"] - int(mon["width"] * 0.38)
                h = mon["height"] - int(mon["height"] * 0.34)
            shot = sct.grab({"left": x, "top": y, "width": w, "height": h})
            frame = np.asarray(shot)[:, :, 2::-1]
            box = find_close_box(frame)
            if box is None:
                continue
            abs_box = (x + box[0], y + box[1], box[2], box[3])
            geo = PanelGeometry(
                abs_box,
                (mon["left"], mon["top"], mon["width"], mon["height"]),
                layout=infer_layout(frame, box))
            if best is None or geo.box[2] * geo.box[3] > best.box[2] * best.box[3]:
                best = geo
        return best
    finally:
        if own:
            sct.close()


class Detector(QThread):
    """Фоновый цикл: раз в detect_ms ищет панель администратора на экране."""
    report_changed = Signal(bool)

    def __init__(self, storage):
        super().__init__()
        self.storage = storage
        self._stop_evt = threading.Event()
        self._lock = threading.Lock()
        self._geo = None
        self._monitor = None
        self._hwnd = None
        self._state = False
        self._pos = 0
        self._neg = 0
        self._misses = 0
        self._full = False
        self.enabled = True

    def run(self):
        try:
            sct = mss.mss()
        except Exception:
            sct = None
        try:
            while not self._stop_evt.is_set():
                if self.enabled:
                    try:
                        self._tick(sct)
                    except Exception:
                        self._neg += 1
                        if self._neg >= 2:
                            self._set_state(False)
                interval = max(150, min(2000, int(self.storage.settings.get("detect_ms", 350))))
                self._stop_evt.wait(interval / 1000)
        finally:
            if sct is not None:
                try:
                    sct.close()
                except Exception:
                    pass

    def stop(self):
        self._stop_evt.set()
        self.wait(2500)

    def restart_interval(self):
        pass  # цикл читает настройку каждый проход

    def state(self):
        return self._state

    def markers_ready(self):
        return True

    def panel_geometry(self):
        with self._lock:
            return self._geo

    def current_rect(self):
        """Монитор, где найдена панель (физ. координаты), либо последний известный."""
        with self._lock:
            if self._geo is not None:
                return self._geo.monitor
            return self._monitor

    def game_hwnd(self):
        """Окно под панелью — чтобы вернуть фокус перед вводом команд."""
        if winapi.is_window(self._hwnd):
            return self._hwnd
        hwnd = winapi.root_window(winapi.foreground_window())
        if hwnd and winapi.window_pid(hwnd) != winapi.own_pid():
            return hwnd
        return None

    def _remember(self, geo):
        hwnd = None
        if geo is not None:
            x, y = geo.point("input")
            hwnd = winapi.root_window(winapi.window_at(x, y))
        with self._lock:
            self._geo = geo
            if geo is not None:
                self._monitor = geo.monitor
                if hwnd:
                    self._hwnd = hwnd

    def _set_state(self, value):
        if value != self._state:
            self._state = value
            self.report_changed.emit(value)

    def _tick(self, sct):
        geo = capture_panel(sct, full=self._full)
        if geo is None and not self._full:
            # Быстрая зона не нашла панель. Раз в несколько проверок смотрим
            # весь монитор — на случай оконного режима и необычного положения.
            self._misses += 1
            if self._misses >= 3:
                self._full = True
                self._misses = 0
                geo = capture_panel(sct, full=True)
        if geo is not None:
            self._misses = 0
            self._pos += 1
            self._neg = 0
            if self._pos >= 2:
                self._set_state(True)
        else:
            self._neg += 1
            self._pos = 0
            if self._neg >= 2:
                if self._state:
                    self._set_state(False)
                # После двух промахов подряд выходим из полного сканирования,
                # но накопленные _misses не трогаем: иначе до него не дойти.
                self._full = False
        self._remember(geo)

    def check_now(self):
        """Немедленная проверка (кнопка в настройках): весь экран целиком."""
        try:
            geo = capture_panel(full=True)
        except Exception:
            geo = None
        self._remember(geo)
        self._pos = 2 if geo is not None else 0
        self._neg = 0 if geo is not None else 2
        self._set_state(geo is not None)
        return geo


class Executor(QObject):
    finished = Signal(bool, str)

    def __init__(self):
        super().__init__()
        self._thread = None
        self._stop = False

    def running(self):
        return self._thread is not None and self._thread.is_alive()

    def stop(self):
        self._stop = True

    def run_plan(self, steps, hwnd=None):
        if self.running():
            return False
        self._stop = False
        self._thread = threading.Thread(target=self._work, args=(steps,), daemon=True)
        self._thread.start()
        return True

    @staticmethod
    def _point(name):
        geo = capture_panel()
        if geo is None:
            geo = capture_panel(full=True)
        if geo is None:
            raise RuntimeError("Панель обращения не найдена на экране. Откройте обращение.")
        if name not in OFFSETS:
            raise RuntimeError("Кнопка «%s» отсутствует в текущей панели." % name)
        x, y = geo.point(name)
        mx, my, mw, mh = geo.monitor
        if not (mx <= x < mx + mw and my <= y < my + mh):
            raise RuntimeError("Точка нажатия оказалась за пределами экрана.")
        return x, y

    def _work(self, steps):
        ok, msg = True, ""
        old_cursor = None
        target_hwnd = None

        def restore_cursor():
            # Возвращаем мышь туда, где она была до начала действия.
            if old_cursor is not None:
                try:
                    winapi.move_abs(*old_cursor)
                except Exception:
                    pass

        try:
            old_cursor = winapi.cursor_pos()
            for kind, val in steps:
                if self._stop:
                    break
                if kind == "click":
                    x, y = self._point(val)
                    hwnd = winapi.root_window(winapi.window_at(x, y))
                    if hwnd:
                        target_hwnd = hwnd
                        winapi.set_foreground(hwnd)
                        time.sleep(0.03)
                    winapi.click(x, y)
                    # Не возвращаем мышь сразу после клика по полю: если увести
                    # курсор из панели, игра может снять фокус с поля ввода, и
                    # Ctrl+V с Enter уйдут уже не в панель. Вернём мышь в конце.
                    time.sleep(0.02)
                elif kind == "type":
                    if target_hwnd and winapi.is_window(target_hwnd):
                        winapi.set_foreground(target_hwnd)
                    winapi.type_text(val)
                elif kind == "paste":
                    if target_hwnd and winapi.is_window(target_hwnd):
                        winapi.set_foreground(target_hwnd)
                    winapi.paste_text(val)
                elif kind == "key":
                    if target_hwnd and winapi.is_window(target_hwnd):
                        winapi.set_foreground(target_hwnd)
                    winapi.tap_vk(val)
                elif kind == "sleep":
                    time.sleep(float(val))
        except Exception as e:
            ok, msg = False, str(e)
        finally:
            restore_cursor()
        self.finished.emit(ok, msg)


class _HotkeyFilter(QAbstractNativeEventFilter):
    """Отдельный нативный фильтр: PySide не вызывает virtual из класса,
    у которого QObject стоит первым в списке баз."""

    def __init__(self, owner):
        super().__init__()
        self.owner = owner

    def nativeEventFilter(self, event_type, message):
        if bytes(event_type) == b"windows_generic_MSG":
            msg = winapi.MSG.from_address(int(message))
            if msg.message == winapi.WM_HOTKEY:
                name = self.owner._map.get(int(msg.wParam))
                if name:
                    self.owner.triggered.emit(name)
                    return True, 0
        return False, 0


class HotkeyManager(QObject):
    """RegisterHotKey + перехват WM_HOTKEY через отдельный нативный фильтр."""
    triggered = Signal(str)

    def __init__(self):
        super().__init__()
        self._map = {}
        self.filter = _HotkeyFilter(self)

    def unregister_all(self):
        for hid in list(self._map):
            winapi.unregister_hotkey(hid)
        self._map.clear()

    def register_all(self, bindings):
        self.unregister_all()
        failures = []
        hid = 1
        for name, text in bindings:
            if not text:
                continue
            parsed = winapi.parse_hotkey(text)
            if parsed is None:
                failures.append((name, text, "не распознано"))
                continue
            if winapi.register_hotkey(hid, *parsed):
                self._map[hid] = name
                hid += 1
            else:
                failures.append((name, text, "сочетание занято другой программой"))
        return failures
