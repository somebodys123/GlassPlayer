# -*- coding: utf-8 -*-
"""Windows 系统集成：毛玻璃、圆角、开机自启、单实例、媒体键"""
import os
import sys
import ctypes

IS_WIN = sys.platform == "win32"

if IS_WIN:
    from ctypes import wintypes
    import winreg

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    try:
        dwmapi = ctypes.WinDLL("dwmapi")
    except OSError:
        dwmapi = None

    kernel32.CreateMutexW.restype = wintypes.HANDLE
    kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
    user32.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
    user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]

WM_HOTKEY = 0x0312
HOTKEY_PLAY, HOTKEY_NEXT, HOTKEY_PREV = 1, 2, 3
_MEDIA_VK = {HOTKEY_PLAY: 0xB3, HOTKEY_NEXT: 0xB0, HOTKEY_PREV: 0xB1}
MOD_NOREPEAT = 0x4000


# ---------------- 毛玻璃 ----------------
class _ACCENT_POLICY(ctypes.Structure):
    _fields_ = [("AccentState", ctypes.c_int), ("AccentFlags", ctypes.c_int),
                ("GradientColor", ctypes.c_uint), ("AnimationId", ctypes.c_int)]


class _WINCOMPATTRDATA(ctypes.Structure):
    _fields_ = [("Attribute", ctypes.c_int), ("Data", ctypes.c_void_p),
                ("SizeOfData", ctypes.c_size_t)]


def apply_glass(hwnd: int, mode: str, tint=(28, 25, 23, 0x30)) -> bool:
    """mode: acrylic（亚克力）/ blur（普通模糊）/ none。返回是否启用了系统模糊。"""
    if not IS_WIN:
        return False
    state = {"acrylic": 4, "blur": 3}.get(mode, 0)
    r, g, b, a = tint
    accent = _ACCENT_POLICY(state, 2, (a << 24) | (b << 16) | (g << 8) | r, 0)
    data = _WINCOMPATTRDATA(19, ctypes.cast(ctypes.pointer(accent), ctypes.c_void_p),
                            ctypes.sizeof(accent))
    try:
        ok = bool(user32.SetWindowCompositionAttribute(wintypes.HWND(hwnd), ctypes.byref(data)))
    except (AttributeError, OSError):
        ok = False
    # Windows 11：系统级圆角，让模糊区域与绘制的圆角一致
    if dwmapi is not None:
        pref = ctypes.c_int(2 if state else 1)  # 2=圆角 1=不圆角
        try:
            dwmapi.DwmSetWindowAttribute(wintypes.HWND(hwnd), 33, ctypes.byref(pref), 4)
        except OSError:
            pass
    return ok and state != 0


def is_win11() -> bool:
    return IS_WIN and sys.getwindowsversion().build >= 22000


# ---------------- 开机自启 ----------------
_RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
_RUN_NAME = "GlassPlayer"


def _launch_command() -> str:
    if getattr(sys, "frozen", False):          # 打包后的 exe
        return f'"{sys.executable}"'
    exe = sys.executable
    pyw = os.path.join(os.path.dirname(exe), "pythonw.exe")
    if os.path.exists(pyw):
        exe = pyw
    return f'"{exe}" "{os.path.abspath(sys.argv[0])}"'


def set_autostart(enable: bool) -> bool:
    if not IS_WIN:
        return False
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
            if enable:
                winreg.SetValueEx(k, _RUN_NAME, 0, winreg.REG_SZ, _launch_command())
            else:
                try:
                    winreg.DeleteValue(k, _RUN_NAME)
                except FileNotFoundError:
                    pass
        return True
    except OSError:
        return False


def is_autostart() -> bool:
    if not IS_WIN:
        return False
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY, 0, winreg.KEY_READ) as k:
            winreg.QueryValueEx(k, _RUN_NAME)
            return True
    except OSError:
        return False


# ---------------- 单实例 ----------------
_mutex = None


def acquire_single_instance() -> bool:
    global _mutex
    if not IS_WIN:
        return True
    _mutex = kernel32.CreateMutexW(None, False, "Local\\GlassPlayer_SingleInstance")
    return ctypes.get_last_error() != 183  # ERROR_ALREADY_EXISTS


# ---------------- 媒体键 ----------------
def register_media_keys(hwnd: int) -> list:
    ok = []
    if not IS_WIN:
        return ok
    for hid, vk in _MEDIA_VK.items():
        if user32.RegisterHotKey(wintypes.HWND(hwnd), hid, MOD_NOREPEAT, vk):
            ok.append(hid)
    return ok


def unregister_media_keys(hwnd: int):
    if not IS_WIN:
        return
    for hid in _MEDIA_VK:
        user32.UnregisterHotKey(wintypes.HWND(hwnd), hid)


def parse_hotkey(message) -> int:
    """从 nativeEvent 的 message 中取出热键 id，不是热键返回 0"""
    if not IS_WIN:
        return 0
    try:
        msg = wintypes.MSG.from_address(int(message))
    except (TypeError, ValueError):
        return 0
    if msg.message == WM_HOTKEY:
        return int(msg.wParam)
    return 0
