"""Слой Windows API на ctypes: ввод, пиксели экрана, окна, глобальные хоткеи.
Память игры не читается, в процесс ничего не внедряется."""
import ctypes
import time
from ctypes import wintypes

user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

ULONG_PTR = ctypes.c_size_t
WPARAM = ctypes.c_size_t
LPARAM = ctypes.c_ssize_t

INPUT_MOUSE, INPUT_KEYBOARD = 0, 1
KEYEVENTF_KEYUP, KEYEVENTF_UNICODE = 0x0002, 0x0004
MOUSEEVENTF_MOVE, MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP = 0x0001, 0x0002, 0x0004
MOUSEEVENTF_ABSOLUTE, MOUSEEVENTF_VIRTUALDESK = 0x8000, 0x4000
MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_WIN, MOD_NOREPEAT = 1, 2, 4, 8, 0x4000
VK_RETURN, VK_ESCAPE, VK_SPACE, VK_TAB = 0x0D, 0x1B, 0x20, 0x09
VK_CONTROL, VK_V = 0x11, 0x56
CF_UNICODETEXT = 13
GMEM_MOVEABLE = 0x0002
GWL_EXSTYLE = -20
WS_EX_NOACTIVATE, WS_EX_TOOLWINDOW = 0x08000000, 0x00000080
WM_HOTKEY = 0x0312


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD),
                ("dwExtraInfo", ULONG_PTR)]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG),
                ("mouseData", wintypes.DWORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [("uMsg", wintypes.DWORD), ("wParamL", wintypes.WORD),
                ("wParamH", wintypes.WORD)]


class _INPUTunion(ctypes.Union):
    _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT), ("hi", HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", _INPUTunion)]


class MSG(ctypes.Structure):
    _fields_ = [("hwnd", wintypes.HWND), ("message", wintypes.UINT),
                ("wParam", WPARAM), ("lParam", LPARAM),
                ("time", wintypes.DWORD), ("pt", wintypes.POINT)]


user32.SendInput.argtypes = (wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int)
user32.SendInput.restype = wintypes.UINT
user32.GetDC.argtypes = (wintypes.HWND,)
user32.GetDC.restype = wintypes.HDC
user32.ReleaseDC.argtypes = (wintypes.HWND, wintypes.HDC)
gdi32.GetPixel.argtypes = (wintypes.HDC, ctypes.c_int, ctypes.c_int)
gdi32.GetPixel.restype = wintypes.COLORREF
user32.RegisterHotKey.argtypes = (wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT)
user32.UnregisterHotKey.argtypes = (wintypes.HWND, ctypes.c_int)
user32.OpenClipboard.argtypes = (wintypes.HWND,)
user32.OpenClipboard.restype = wintypes.BOOL
user32.CloseClipboard.argtypes = ()
user32.CloseClipboard.restype = wintypes.BOOL
user32.EmptyClipboard.argtypes = ()
user32.EmptyClipboard.restype = wintypes.BOOL
user32.SetClipboardData.argtypes = (wintypes.UINT, wintypes.HANDLE)
user32.SetClipboardData.restype = wintypes.HANDLE
kernel32.GlobalAlloc.argtypes = (wintypes.UINT, ctypes.c_size_t)
kernel32.GlobalAlloc.restype = wintypes.HGLOBAL
kernel32.GlobalLock.argtypes = (wintypes.HGLOBAL,)
kernel32.GlobalLock.restype = wintypes.LPVOID
kernel32.GlobalUnlock.argtypes = (wintypes.HGLOBAL,)
kernel32.GlobalUnlock.restype = wintypes.BOOL
kernel32.GlobalFree.argtypes = (wintypes.HGLOBAL,)
kernel32.GlobalFree.restype = wintypes.HGLOBAL
user32.WindowFromPoint.argtypes = (wintypes.POINT,)
user32.WindowFromPoint.restype = wintypes.HWND
user32.GetAncestor.argtypes = (wintypes.HWND, wintypes.UINT)
user32.GetAncestor.restype = wintypes.HWND
user32.GetForegroundWindow.restype = wintypes.HWND
user32.GetWindowThreadProcessId.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.DWORD))

_get_long = getattr(user32, "GetWindowLongPtrW", user32.GetWindowLongW)
_set_long = getattr(user32, "SetWindowLongPtrW", user32.SetWindowLongW)
_get_long.argtypes = (wintypes.HWND, ctypes.c_int)
_get_long.restype = ctypes.c_ssize_t
_set_long.argtypes = (wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t)
_set_long.restype = ctypes.c_ssize_t


def set_dpi_aware():
    try:
        user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))  # PER_MONITOR_AWARE_V2
    except Exception:
        try:
            user32.SetProcessDPIAware()
        except Exception:
            pass


def single_instance_mutex(name):
    handle = kernel32.CreateMutexW(None, False, name)
    return handle, kernel32.GetLastError() != 183


def message_box(text, title):
    user32.MessageBoxW(None, text, title, 0x40)


def is_admin():
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def set_clipboard_text(text):
    """Поместить Unicode-текст в буфер обмена, сохранив содержимое на замену."""
    clipboard_text = str(text).replace("\r\n", "\n").replace("\r", "\n").replace("\n", "\r\n")
    payload = (clipboard_text + "\0").encode("utf-16-le")
    last_error = None
    for _ in range(8):
        if not user32.OpenClipboard(None):
            last_error = ctypes.get_last_error()
            time.sleep(0.025)
            continue
        handle = None
        try:
            if not user32.EmptyClipboard():
                raise OSError(ctypes.get_last_error(), "Не удалось очистить буфер обмена")
            handle = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(payload))
            if not handle:
                raise OSError(ctypes.get_last_error(), "GlobalAlloc для буфера обмена не прошёл")
            target = kernel32.GlobalLock(handle)
            if not target:
                raise OSError(ctypes.get_last_error(), "GlobalLock для буфера обмена не прошёл")
            try:
                ctypes.memmove(target, payload, len(payload))
            finally:
                kernel32.GlobalUnlock(handle)
            if not user32.SetClipboardData(CF_UNICODETEXT, handle):
                raise OSError(ctypes.get_last_error(), "SetClipboardData не прошёл")
            handle = None  # Система получила владение памятью.
            return
        finally:
            if handle:
                kernel32.GlobalFree(handle)
            user32.CloseClipboard()
    raise OSError(last_error or 1, "Буфер обмена занят")


def _send(*inputs):
    arr = (INPUT * len(inputs))(*inputs)
    if user32.SendInput(len(inputs), arr, ctypes.sizeof(INPUT)) != len(inputs):
        raise OSError(ctypes.get_last_error(), "SendInput не прошёл (запустите от администратора)")


def _key(vk=0, scan=0, flags=0):
    return INPUT(type=INPUT_KEYBOARD, u=_INPUTunion(ki=KEYBDINPUT(vk, scan, flags, 0, 0)))


def paste_text(text):
    """Вставить Unicode-текст в активное поле через Ctrl+V.

    Клавиши отправляем не одним пакетом, а с паузами: часть игр (CEF/Chromium)
    иначе не успевает обработать сочетание и вставка теряется.
    """
    set_clipboard_text(text)
    time.sleep(0.05)
    _send(_key(vk=VK_CONTROL))
    time.sleep(0.015)
    _send(_key(vk=VK_V), _key(vk=VK_V, flags=KEYEVENTF_KEYUP))
    time.sleep(0.015)
    _send(_key(vk=VK_CONTROL, flags=KEYEVENTF_KEYUP))


def tap_vk(vk):
    _send(_key(vk=vk))
    time.sleep(0.015)
    _send(_key(vk=vk, flags=KEYEVENTF_KEYUP))


def type_text(text):
    """Юникод-ввод整 строки; переносы строк — настоящим Enter."""
    for i, line in enumerate(text.split("\n")):
        if i:
            tap_vk(VK_RETURN)
            time.sleep(0.02)
        events = []
        for ch in line:
            code = ord(ch)
            if code > 0xFFFF:
                code -= 0x10000
                units = (0xD800 + (code >> 10), 0xDC00 + (code & 0x3FF))
            else:
                units = (code,)
            for u in units:
                events.append(_key(scan=u, flags=KEYEVENTF_UNICODE))
                events.append(_key(scan=u, flags=KEYEVENTF_UNICODE | KEYEVENTF_KEYUP))
        if events:
            _send(*events)


def _virtual_screen():
    return (user32.GetSystemMetrics(76), user32.GetSystemMetrics(77),
            user32.GetSystemMetrics(78), user32.GetSystemMetrics(79))


def move_abs(x, y):
    vx, vy, vw, vh = _virtual_screen()
    nx = round((x - vx) * 65535 / max(vw - 1, 1))
    ny = round((y - vy) * 65535 / max(vh - 1, 1))
    _send(INPUT(type=INPUT_MOUSE, u=_INPUTunion(
        mi=MOUSEINPUT(nx, ny, 0, MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE | MOUSEEVENTF_VIRTUALDESK, 0, 0))))


def click(x, y, settle=0.03):
    move_abs(x, y)
    time.sleep(settle)
    _send(INPUT(type=INPUT_MOUSE, u=_INPUTunion(mi=MOUSEINPUT(0, 0, 0, MOUSEEVENTF_LEFTDOWN, 0, 0))),
          INPUT(type=INPUT_MOUSE, u=_INPUTunion(mi=MOUSEINPUT(0, 0, 0, MOUSEEVENTF_LEFTUP, 0, 0))))


def cursor_pos():
    pt = wintypes.POINT()
    user32.GetCursorPos(ctypes.byref(pt))
    return pt.x, pt.y


def get_pixel(x, y):
    hdc = user32.GetDC(None)
    try:
        c = gdi32.GetPixel(hdc, int(x), int(y))
        if c == 0xFFFFFFFF:
            return None
        return (c & 0xFF, (c >> 8) & 0xFF, (c >> 16) & 0xFF)
    finally:
        user32.ReleaseDC(None, hdc)


def find_window(title_sub):
    """Первое видимое окно с подстрокой в заголовке, кроме окон нашей программы."""
    sub = title_sub.lower().strip()
    own_pid = kernel32.GetCurrentProcessId()
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cb(hwnd, _):
        if user32.IsWindowVisible(hwnd):
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value != own_pid:
                n = user32.GetWindowTextLengthW(hwnd)
                if n:
                    buf = ctypes.create_unicode_buffer(n + 1)
                    user32.GetWindowTextW(hwnd, buf, n + 1)
                    if sub and sub in buf.value.lower():
                        found.append(hwnd)
                        return False
        return True

    user32.EnumWindows(cb, 0)
    return found[0] if found else None


def is_window(hwnd):
    return bool(hwnd) and bool(user32.IsWindow(hwnd))


def client_rect(hwnd):
    """(left, top, width, height) клиентской области в физических координатах экрана."""
    r = wintypes.RECT()
    if not user32.GetClientRect(hwnd, ctypes.byref(r)):
        return None
    pt = wintypes.POINT(0, 0)
    user32.ClientToScreen(hwnd, ctypes.byref(pt))
    w, h = r.right - r.left, r.bottom - r.top
    if w < 100 or h < 100:
        return None
    return pt.x, pt.y, w, h


def set_foreground(hwnd):
    try:
        user32.SetForegroundWindow(hwnd)
    except Exception:
        pass


def foreground_window():
    return user32.GetForegroundWindow()


def window_at(x, y):
    """Окно под точкой экрана (может быть дочерним)."""
    pt = wintypes.POINT(int(x), int(y))
    return user32.WindowFromPoint(pt)


def root_window(hwnd):
    """Верхнее окно для дочернего окна (GA_ROOT)."""
    if not hwnd:
        return None
    return user32.GetAncestor(hwnd, 2) or hwnd


def window_pid(hwnd):
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return pid.value


def own_pid():
    return kernel32.GetCurrentProcessId()


def register_hotkey(hid, mods, vk):
    return bool(user32.RegisterHotKey(None, hid, mods | MOD_NOREPEAT, vk))


def unregister_hotkey(hid):
    user32.UnregisterHotKey(None, hid)


def make_no_activate(hwnd):
    style = _get_long(hwnd, GWL_EXSTYLE)
    _set_long(hwnd, GWL_EXSTYLE, style | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW)


def vk_from_name(name):
    name = name.upper().strip()
    if len(name) == 1 and name.isalnum():
        return ord(name)
    if name.startswith("F") and name[1:].isdigit():
        n = int(name[1:])
        if 1 <= n <= 24:
            return 0x70 + n - 1
    table = {"SPACE": VK_SPACE, "TAB": VK_TAB, "ENTER": VK_RETURN, "RETURN": VK_RETURN,
             "ESC": VK_ESCAPE, "ESCAPE": VK_ESCAPE, "HOME": 0x24, "END": 0x23,
             "INSERT": 0x2D, "DELETE": 0x2E, "PGUP": 0x21, "PGDN": 0x22,
             "UP": 0x26, "DOWN": 0x28, "LEFT": 0x25, "RIGHT": 0x27}
    return table.get(name)


def parse_hotkey(text):
    """'Ctrl+Shift+F7' -> (mods, vk) либо None."""
    parts = [p.strip() for p in (text or "").split("+") if p.strip()]
    if not parts:
        return None
    mods, vk = 0, None
    for p in parts:
        u = p.upper()
        if u in ("CTRL", "CONTROL"):
            mods |= MOD_CONTROL
        elif u == "SHIFT":
            mods |= MOD_SHIFT
        elif u == "ALT":
            mods |= MOD_ALT
        elif u in ("WIN", "META"):
            mods |= MOD_WIN
        else:
            vk = vk_from_name(p)
            if vk is None:
                return None
    if vk is None:
        return None
    return mods, vk