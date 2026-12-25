"""Native Win32 desktop automation & UI Automation primitives (zero core deps)."""

from __future__ import annotations

import base64
import ctypes
import ctypes.wintypes as wt
import io
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

IS_WINDOWS = sys.platform == "win32"

if IS_WINDOWS:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    psapi = ctypes.WinDLL("psapi", use_last_error=True)

    # Enable per-monitor DPI awareness so coordinates match physical screen pixels
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            user32.SetProcessDPIAware()
        except Exception:
            pass

    SW_MINIMIZE = 6
    SW_MAXIMIZE = 3
    SW_RESTORE = 9
    WM_CLOSE = 0x0010
    CF_UNICODETEXT = 13
    GMEM_MOVEABLE = 0x0002
    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000

    INPUT_MOUSE = 0
    INPUT_KEYBOARD = 1
    MOUSEEVENTF_LEFTDOWN = 0x0002
    MOUSEEVENTF_LEFTUP = 0x0004
    MOUSEEVENTF_RIGHTDOWN = 0x0008
    MOUSEEVENTF_RIGHTUP = 0x0010
    MOUSEEVENTF_MIDDLEDOWN = 0x0020
    MOUSEEVENTF_MIDDLEUP = 0x0040
    MOUSEEVENTF_WHEEL = 0x0800
    KEYEVENTF_UNICODE = 0x0004
    KEYEVENTF_KEYUP = 0x0002

    VK_MAP = {
        "ctrl": 0x11, "control": 0x11, "alt": 0x12, "shift": 0x10, "win": 0x5B,
        "enter": 0x0D, "return": 0x0D, "tab": 0x09, "esc": 0x1B, "escape": 0x1B,
        "space": 0x20, "backspace": 0x08, "delete": 0x2E, "home": 0x24, "end": 0x23,
        "pageup": 0x21, "pagedown": 0x22,
        "up": 0x26, "down": 0x28, "left": 0x25, "right": 0x27,
        "f1": 0x70, "f2": 0x71, "f3": 0x72, "f4": 0x73, "f5": 0x74, "f6": 0x75,
        "f7": 0x76, "f8": 0x77, "f9": 0x78, "f10": 0x79, "f11": 0x7A, "f12": 0x7B,
    }

    class RECT(ctypes.Structure):
        _fields_ = [("left", wt.LONG), ("top", wt.LONG), ("right", wt.LONG), ("bottom", wt.LONG)]

    class POINT(ctypes.Structure):
        _fields_ = [("x", wt.LONG), ("y", wt.LONG)]

    class MONITORINFOEXW(ctypes.Structure):
        _fields_ = [
            ("cbSize", wt.DWORD),
            ("rcMonitor", RECT),
            ("rcWork", RECT),
            ("dwFlags", wt.DWORD),
            ("szDevice", wt.WCHAR * 32),
        ]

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

    # Explicit 64-bit-safe Win32 signatures to prevent pointer/HANDLE truncation
    kernel32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
    kernel32.OpenProcess.restype = wt.HANDLE
    kernel32.CloseHandle.argtypes = [wt.HANDLE]
    kernel32.CloseHandle.restype = wt.BOOL
    kernel32.QueryFullProcessImageNameW.argtypes = [wt.HANDLE, wt.DWORD, wt.LPWSTR, ctypes.POINTER(wt.DWORD)]
    kernel32.QueryFullProcessImageNameW.restype = wt.BOOL
    kernel32.GlobalAlloc.argtypes = [wt.UINT, ctypes.c_size_t]
    kernel32.GlobalAlloc.restype = wt.HGLOBAL
    kernel32.GlobalLock.argtypes = [wt.HGLOBAL]
    kernel32.GlobalLock.restype = ctypes.c_void_p
    kernel32.GlobalUnlock.argtypes = [wt.HGLOBAL]
    kernel32.GlobalUnlock.restype = wt.BOOL

    user32.GetForegroundWindow.argtypes = []
    user32.GetForegroundWindow.restype = wt.HWND
    user32.IsWindowVisible.argtypes = [wt.HWND]
    user32.IsWindowVisible.restype = wt.BOOL
    user32.IsIconic.argtypes = [wt.HWND]
    user32.IsIconic.restype = wt.BOOL
    user32.IsZoomed.argtypes = [wt.HWND]
    user32.IsZoomed.restype = wt.BOOL
    user32.GetWindowTextLengthW.argtypes = [wt.HWND]
    user32.GetWindowTextLengthW.restype = ctypes.c_int
    user32.GetWindowTextW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]
    user32.GetWindowTextW.restype = ctypes.c_int
    user32.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]
    user32.GetWindowThreadProcessId.restype = wt.DWORD
    user32.GetWindowRect.argtypes = [wt.HWND, ctypes.POINTER(RECT)]
    user32.GetWindowRect.restype = wt.BOOL
    user32.ShowWindow.argtypes = [wt.HWND, ctypes.c_int]
    user32.ShowWindow.restype = wt.BOOL
    user32.SetForegroundWindow.argtypes = [wt.HWND]
    user32.SetForegroundWindow.restype = wt.BOOL
    user32.MoveWindow.argtypes = [wt.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wt.BOOL]
    user32.MoveWindow.restype = wt.BOOL
    user32.PostMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
    user32.PostMessageW.restype = wt.BOOL
    user32.GetCursorPos.argtypes = [ctypes.POINTER(POINT)]
    user32.GetCursorPos.restype = wt.BOOL
    user32.SetCursorPos.argtypes = [ctypes.c_int, ctypes.c_int]
    user32.SetCursorPos.restype = wt.BOOL
    user32.WindowFromPoint.argtypes = [POINT]
    user32.WindowFromPoint.restype = wt.HWND
    user32.OpenClipboard.argtypes = [wt.HWND]
    user32.OpenClipboard.restype = wt.BOOL
    user32.CloseClipboard.argtypes = []
    user32.CloseClipboard.restype = wt.BOOL
    user32.EmptyClipboard.argtypes = []
    user32.EmptyClipboard.restype = wt.BOOL
    user32.GetClipboardData.argtypes = [wt.UINT]
    user32.GetClipboardData.restype = wt.HANDLE
    user32.SetClipboardData.argtypes = [wt.UINT, wt.HANDLE]
    user32.SetClipboardData.restype = wt.HANDLE
    user32.GetMonitorInfoW.argtypes = [wt.HMONITOR, ctypes.POINTER(MONITORINFOEXW)]
    user32.GetMonitorInfoW.restype = wt.BOOL


def _require_windows() -> None:
    if not IS_WINDOWS:
        raise RuntimeError("win-desktop-mcp native Win32 actions require Windows.")


def _process_name_for_hwnd(hwnd: int) -> tuple[int, str]:
    pid = wt.DWORD(0)
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if not pid.value:
        return 0, ""
    hproc = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
    if not hproc:
        return int(pid.value), ""
    try:
        buf = ctypes.create_unicode_buffer(260)
        size = wt.DWORD(260)
        if kernel32.QueryFullProcessImageNameW(hproc, 0, buf, ctypes.byref(size)):
            return int(pid.value), Path(buf.value).name
        return int(pid.value), ""
    finally:
        kernel32.CloseHandle(hproc)


def list_screens() -> list[dict[str, Any]]:
    _require_windows()
    screens: list[dict[str, Any]] = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HMONITOR, wt.HDC, ctypes.POINTER(RECT), wt.LPARAM)
    def cb(hmon: int, _hdc: int, _lprect: Any, _lparam: int) -> bool:
        info = MONITORINFOEXW()
        info.cbSize = ctypes.sizeof(MONITORINFOEXW)
        if user32.GetMonitorInfoW(hmon, ctypes.byref(info)):
            r = info.rcMonitor
            screens.append({
                "device": info.szDevice,
                "primary": bool(info.dwFlags & 1),
                "x": r.left,
                "y": r.top,
                "width": r.right - r.left,
                "height": r.bottom - r.top,
            })
        return True

    user32.EnumDisplayMonitors(0, 0, cb, 0)
    return screens


def list_windows(query: str = "") -> list[dict[str, Any]]:
    _require_windows()
    results: list[dict[str, Any]] = []
    fg = int(user32.GetForegroundWindow() or 0)
    q = query.strip().lower()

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
        pid, app = _process_name_for_hwnd(hwnd)
        if q and (q not in title.lower()) and (q not in app.lower()):
            return True
        rect = RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(rect))
        results.append({
            "hwnd": int(hwnd),
            "title": title,
            "app": app,
            "pid": pid,
            "active": int(hwnd) == fg,
            "minimized": bool(user32.IsIconic(hwnd)),
            "maximized": bool(user32.IsZoomed(hwnd)),
            "x": rect.left,
            "y": rect.top,
            "width": rect.right - rect.left,
            "height": rect.bottom - rect.top,
        })
        return True

    user32.EnumWindows(callback, 0)
    return results


def find_window(query: str) -> dict[str, Any] | None:
    wins = list_windows(query)
    return wins[0] if wins else None


def focus_window(hwnd: int) -> bool:
    _require_windows()
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, SW_RESTORE)
    return bool(user32.SetForegroundWindow(hwnd))


def minimize_window(hwnd: int) -> bool:
    _require_windows()
    return bool(user32.ShowWindow(hwnd, SW_MINIMIZE))


def maximize_window(hwnd: int) -> bool:
    _require_windows()
    return bool(user32.ShowWindow(hwnd, SW_MAXIMIZE))


def move_window(hwnd: int, x: int, y: int, width: int, height: int) -> bool:
    _require_windows()
    return bool(user32.MoveWindow(hwnd, int(x), int(y), int(width), int(height), True))


def close_window(hwnd: int) -> bool:
    _require_windows()
    return bool(user32.PostMessageW(hwnd, WM_CLOSE, 0, 0))


def cursor_position() -> dict[str, Any]:
    _require_windows()
    pt = POINT()
    user32.GetCursorPos(ctypes.byref(pt))
    hwnd = int(user32.WindowFromPoint(pt) or 0)
    return {"x": pt.x, "y": pt.y, "hwnd_under_cursor": hwnd}


def mouse_click(x: int, y: int, button: str = "left", double: bool = False) -> None:
    _require_windows()
    user32.SetCursorPos(int(x), int(y))
    if button == "right":
        down, up = MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP
    elif button == "middle":
        down, up = MOUSEEVENTF_MIDDLEDOWN, MOUSEEVENTF_MIDDLEUP
    else:
        down, up = MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP
    clicks = 2 if double else 1
    for _ in range(clicks):
        inputs = (INPUT * 2)(
            INPUT(type=INPUT_MOUSE, union=INPUT_UNION(mi=MOUSEINPUT(0, 0, 0, down, 0, None))),
            INPUT(type=INPUT_MOUSE, union=INPUT_UNION(mi=MOUSEINPUT(0, 0, 0, up, 0, None))),
        )
        user32.SendInput(2, inputs, ctypes.sizeof(INPUT))
        if double:
            time.sleep(0.05)


def mouse_drag(x1: int, y1: int, x2: int, y2: int, steps: int = 12, duration_ms: int = 250) -> None:
    _require_windows()
    steps = max(2, min(60, int(steps)))
    sleep_s = max(0.005, (duration_ms / 1000.0) / steps)
    user32.SetCursorPos(int(x1), int(y1))
    down = INPUT(type=INPUT_MOUSE, union=INPUT_UNION(mi=MOUSEINPUT(0, 0, 0, MOUSEEVENTF_LEFTDOWN, 0, None)))
    user32.SendInput(1, ctypes.byref(down), ctypes.sizeof(INPUT))
    for i in range(1, steps + 1):
        nx = int(x1 + (x2 - x1) * (i / steps))
        ny = int(y1 + (y2 - y1) * (i / steps))
        user32.SetCursorPos(nx, ny)
        time.sleep(sleep_s)
    up = INPUT(type=INPUT_MOUSE, union=INPUT_UNION(mi=MOUSEINPUT(0, 0, 0, MOUSEEVENTF_LEFTUP, 0, None)))
    user32.SendInput(1, ctypes.byref(up), ctypes.sizeof(INPUT))


def mouse_scroll(delta: int, x: int | None = None, y: int | None = None) -> None:
    _require_windows()
    if x is not None and y is not None:
        user32.SetCursorPos(int(x), int(y))
    # 120 = one notch up, -120 = one notch down
    wheel = ctypes.c_uint32(int(delta) * 120).value
    inp = INPUT(type=INPUT_MOUSE, union=INPUT_UNION(mi=MOUSEINPUT(0, 0, wheel, MOUSEEVENTF_WHEEL, 0, None)))
    user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))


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


def press_hotkey(combo: str, repeat: int = 1) -> None:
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

    for _ in range(max(1, min(20, int(repeat)))):
        downs = [INPUT(type=INPUT_KEYBOARD, union=INPUT_UNION(ki=KEYBDINPUT(vk, 0, 0, 0, None))) for vk in vks]
        ups = [INPUT(type=INPUT_KEYBOARD, union=INPUT_UNION(ki=KEYBDINPUT(vk, 0, KEYEVENTF_KEYUP, 0, None))) for vk in reversed(vks)]
        seq = downs + ups
        arr = (INPUT * len(seq))(*seq)
        user32.SendInput(len(seq), arr, ctypes.sizeof(INPUT))
        if repeat > 1:
            time.sleep(0.05)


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


def capture_screenshot(output_path: str | None = None, bbox: tuple[int, int, int, int] | None = None) -> dict[str, Any]:
    try:
        from PIL import ImageGrab  # type: ignore
    except ImportError as exc:
        raise RuntimeError("Install optional dependency 'Pillow' for screenshot capture: pip install Pillow") from exc
    img = ImageGrab.grab(bbox=bbox)
    if output_path:
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        img.save(output_path)
        return {"saved": output_path, "width": img.width, "height": img.height}
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return {
        "width": img.width,
        "height": img.height,
        "base64_png": base64.b64encode(buf.getvalue()).decode("ascii"),
    }


def ui_tree(hwnd: int | None = None, query: str = "", max_items: int = 80) -> list[dict[str, Any]]:
    """Inspect Windows UI Automation accessibility tree via built-in .NET UIAutomationClient (zero pip deps)."""
    _require_windows()
    target_hwnd = int(hwnd) if hwnd is not None else int(user32.GetForegroundWindow() or 0)
    if not target_hwnd:
        return []
    safe_q = query.replace("'", "''")
    ps = rf"""
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
$root = [System.Windows.Automation.AutomationElement]::FromHandle([IntPtr]{target_hwnd})
if (-not $root) {{ '[]'; exit 0 }}
$cond = [System.Windows.Automation.Condition]::TrueCondition
$nodes = $root.FindAll([System.Windows.Automation.TreeScope]::Descendants, $cond)
$q = '{safe_q}'.ToLower()
$out = New-Object System.Collections.ArrayList
for ($i = 0; $i -lt $nodes.Count -and $out.Count -lt {int(max_items)}; $i++) {{
    $el = $nodes.Item($i)
    try {{
        $name = $el.Current.Name
        $ctype = $el.Current.ControlType.ProgrammaticName -replace '^ControlType\.', ''
        $rect = $el.Current.BoundingRectangle
        if ([double]::IsInfinity($rect.Width) -or $rect.Width -le 0 -or $rect.Height -le 0) {{ continue }}
        if (-not $name -and $ctype -notin @('Edit','Button','TabItem','MenuItem','Hyperlink','CheckBox')) {{ continue }}
        if ($q -and (($name -as [string]).ToLower() -notlike "*$q*") -and ($ctype.ToLower() -notlike "*$q*")) {{ continue }}
        [void]$out.Add([PSCustomObject]@{{
            name = $name
            type = $ctype
            cx   = [int]($rect.Left + $rect.Width / 2)
            cy   = [int]($rect.Top + $rect.Height / 2)
            x    = [int]$rect.Left
            y    = [int]$rect.Top
            w    = [int]$rect.Width
            h    = [int]$rect.Height
        }})
    }} catch {{}}
}}
if ($out.Count -eq 0) {{ '[]' }} else {{ $out | ConvertTo-Json -Compress }}
"""
    res = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=15)
    raw = (res.stdout or "").strip()
    if not raw or raw == "[]":
        return []
    parsed = json.loads(raw)
    return parsed if isinstance(parsed, list) else [parsed]


def wait_for_window(title_query: str, timeout_ms: int = 5000, poll_ms: int = 200) -> dict[str, Any] | None:
    deadline = time.monotonic() + (max(100, timeout_ms) / 1000.0)
    while time.monotonic() <= deadline:
        w = find_window(title_query)
        if w:
            return w
        time.sleep(max(0.05, poll_ms / 1000.0))
    return None


def launch_app(command: str, args: list[str] | None = None) -> int:
    proc = subprocess.Popen([command, *(args or [])])
    return proc.pid


def doctor_info() -> dict[str, Any]:
    has_pillow = False
    try:
        import PIL  # type: ignore  # noqa: F401
        has_pillow = True
    except ImportError:
        pass
    screens = list_screens() if IS_WINDOWS else []
    win_count = len(list_windows()) if IS_WINDOWS else 0
    return {
        "platform": sys.platform,
        "python": sys.version.split()[0],
        "is_windows": IS_WINDOWS,
        "pillow_installed": has_pillow,
        "screens": len(screens),
        "visible_windows": win_count,
    }
