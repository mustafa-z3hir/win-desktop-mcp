"""Native Win32 desktop automation primitives using ctypes (zero external deps)."""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import subprocess
import sys
import time
from typing import Any

IS_WINDOWS = sys.platform == "win32"

if IS_WINDOWS:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

    SW_RESTORE = 9
    WM_CLOSE = 0x0010
    CF_UNICODETEXT = 13
    GMEM_MOVEABLE = 0x0002

    INPUT_MOUSE = 0
    INPUT_KEYBOARD = 1
    MOUSEEVENTF_LEFTDOWN = 0x0002
    MOUSEEVENTF_LEFTUP = 0x0004
    MOUSEEVENTF_RIGHTDOWN = 0x0008
    MOUSEEVENTF_RIGHTUP = 0x0010
    KEYEVENTF_UNICODE = 0x0004
    KEYEVENTF_KEYUP = 0x0002

    VK_MAP = {
        "ctrl": 0x11, "control": 0x11, "alt": 0x12, "shift": 0x10, "win": 0x5B,
        "enter": 0x0D, "return": 0x0D, "tab": 0x09, "esc": 0x1B, "escape": 0x1B,
        "space": 0x20, "backspace": 0x08, "delete": 0x2E,
        "up": 0x26, "down": 0x28, "left": 0x25, "right": 0x27,
        "f1": 0x70, "f2": 0x71, "f3": 0x72, "f4": 0x73, "f5": 0x74,
        "f11": 0x7A, "f12": 0x7B,
    }

    class RECT(ctypes.Structure):
        _fields_ = [("left", wt.LONG), ("top", wt.LONG), ("right", wt.LONG), ("bottom", wt.LONG)]

    class MOUSEINPUT(ctypes.Structure):
        _fields_ = [
            ("dx", wt.LONG), ("dy", wt.LONG), ("mouseData", wt.DWORD),
            ("dwFlags", wt.DWORD), ("time", wt.DWORD), ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong)),
        ]

    class KEYBDINPUT(ctypes.Structure):
        _fields_ = [
            ("wVk", wt.WORD), ("wScan", wt.WORD), ("dwFlags", wt.DWORD),
            ("time", wt.DWORD), ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong)),
        ]

    class INPUT_UNION(ctypes.Union):
        _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT)]

    class INPUT(ctypes.Structure):
        _fields_ = [("type", wt.DWORD), ("union", INPUT_UNION)]


def _require_windows() -> None:
    if not IS_WINDOWS:
        raise RuntimeError("win-desktop-mcp native Win32 actions require Windows.")


def list_windows() -> list[dict[str, Any]]:
    _require_windows()
    results: list[dict[str, Any]] = []
    fg = user32.GetForegroundWindow()

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def callback(hwnd: int, _lparam: int) -> bool:
        if not user32.IsWindowVisible(hwnd):
            return True
        length = user32.GetWindowTextLengthW(hwnd)
        if length <= 0:
            return True
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buf, length + 1)
        title = buf.value.strip()
        if not title:
            return True
        rect = RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(rect))
        results.append({
            "hwnd": int(hwnd),
            "title": title,
            "active": int(hwnd) == int(fg),
            "x": rect.left,
            "y": rect.top,
            "width": rect.right - rect.left,
            "height": rect.bottom - rect.top,
        })
        return True

    user32.EnumWindows(callback, 0)
    return results


def find_window(title_query: str) -> dict[str, Any] | None:
    q = title_query.lower()
    for w in list_windows():
        if q in w["title"].lower():
            return w
    return None


def focus_window(hwnd: int) -> bool:
    _require_windows()
    user32.ShowWindow(hwnd, SW_RESTORE)
    return bool(user32.SetForegroundWindow(hwnd))


def move_window(hwnd: int, x: int, y: int, width: int, height: int) -> bool:
    _require_windows()
    return bool(user32.MoveWindow(hwnd, x, y, width, height, True))


def close_window(hwnd: int) -> bool:
    _require_windows()
    return bool(user32.PostMessageW(hwnd, WM_CLOSE, 0, 0))


def mouse_click(x: int, y: int, button: str = "left", double: bool = False) -> None:
    _require_windows()
    user32.SetCursorPos(int(x), int(y))
    down = MOUSEEVENTF_RIGHTDOWN if button == "right" else MOUSEEVENTF_LEFTDOWN
    up = MOUSEEVENTF_RIGHTUP if button == "right" else MOUSEEVENTF_LEFTUP
    clicks = 2 if double else 1
    for _ in range(clicks):
        inputs = (INPUT * 2)(
            INPUT(type=INPUT_MOUSE, union=INPUT_UNION(mi=MOUSEINPUT(0, 0, 0, down, 0, None))),
            INPUT(type=INPUT_MOUSE, union=INPUT_UNION(mi=MOUSEINPUT(0, 0, 0, up, 0, None))),
        )
        user32.SendInput(2, inputs, ctypes.sizeof(INPUT))
        if double:
            time.sleep(0.05)


def type_text(text: str, delay_ms: int = 0) -> None:
    _require_windows()
    for ch in text:
        code = ord(ch)
        inputs = (INPUT * 2)(
            INPUT(type=INPUT_KEYBOARD, union=INPUT_UNION(ki=KEYBDINPUT(0, code, KEYEVENTF_UNICODE, 0, None))),
            INPUT(type=INPUT_KEYBOARD, union=INPUT_UNION(ki=KEYBDINPUT(0, code, KEYEVENTF_UNICODE | KEYEVENTF_KEYUP, 0, None))),
        )
        user32.SendInput(2, inputs, ctypes.sizeof(INPUT))
        if delay_ms > 0:
            time.sleep(delay_ms / 1000.0)


def press_hotkey(combo: str) -> None:
    _require_windows()
    keys = [k.strip().lower() for k in combo.split("+") if k.strip()]
    vks: list[int] = []
    for k in keys:
        if k in VK_MAP:
            vks.append(VK_MAP[k])
        elif len(k) == 1:
            vks.append(ord(k.upper()))
        else:
            raise ValueError(f"Unsupported key token: '{k}'")

    downs = [INPUT(type=INPUT_KEYBOARD, union=INPUT_UNION(ki=KEYBDINPUT(vk, 0, 0, 0, None))) for vk in vks]
    ups = [INPUT(type=INPUT_KEYBOARD, union=INPUT_UNION(ki=KEYBDINPUT(vk, 0, KEYEVENTF_KEYUP, 0, None))) for vk in reversed(vks)]
    seq = downs + ups
    arr = (INPUT * len(seq))(*seq)
    user32.SendInput(len(seq), arr, ctypes.sizeof(INPUT))


def clipboard_get() -> str:
    _require_windows()
    if not user32.OpenClipboard(0):
        return ""
    try:
        handle = user32.GetClipboardData(CF_UNICODETEXT)
        if not handle:
            return ""
        ptr = kernel32.GlobalLock(handle)
        if not ptr:
            return ""
        try:
            return ctypes.wstring_at(ptr)
        finally:
            kernel32.GlobalUnlock(handle)
    finally:
        user32.CloseClipboard()


def clipboard_set(text: str) -> None:
    _require_windows()
    data = (text + "\0").encode("utf-16-le")
    if not user32.OpenClipboard(0):
        raise RuntimeError("Could not open Windows clipboard.")
    try:
        user32.EmptyClipboard()
        hmem = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(data))
        ptr = kernel32.GlobalLock(hmem)
        ctypes.memmove(ptr, data, len(data))
        kernel32.GlobalUnlock(hmem)
        user32.SetClipboardData(CF_UNICODETEXT, hmem)
    finally:
        user32.CloseClipboard()


def capture_screenshot(output_path: str) -> str:
    try:
        from PIL import ImageGrab  # type: ignore
    except ImportError as exc:
        raise RuntimeError("Install optional dependency 'Pillow' for screenshot capture: pip install Pillow") from exc
    img = ImageGrab.grab()
    img.save(output_path)
    return output_path


def launch_app(command: str, args: list[str] | None = None) -> int:
    proc = subprocess.Popen([command, *(args or [])])
    return proc.pid
