# win-desktop-mcp

A lightweight, zero-dependency **Windows Desktop Control MCP (Model Context Protocol)** server written in Python using native **Win32 API (`ctypes` / `user32.dll`)** and stdio **JSON-RPC 2.0**. Designed for AI coding agents (Antigravity, Claude Desktop, Cursor, Windsurf) with built-in **per-app safety allowlists** and **dry-run mode**.

## Features
- **Zero Core Dependencies:** Runs out of the box on Python 3.10+ on Windows using native `user32.dll` / `kernel32.dll` bindings.
- **11 Built-In Desktop Tools:**
  - `list_windows`, `focus_window`, `move_window`, `close_window`
  - `mouse_click` (left/right/double), `type_text` (full Unicode / Turkish character support), `press_hotkey`
  - `clipboard_get`, `clipboard_set`
  - `capture_screenshot` (optional `Pillow`), `launch_app`
- **Built-In Safety Controls:**
  - `WIN_MCP_ALLOWLIST`: Comma-separated list of allowed window titles/apps (e.g. `notepad,chrome,code`).
  - `WIN_MCP_DRY_RUN=1`: Simulates mutating actions without touching your desktop.

## Installation
```bash
pip install -e .
# Optional: enable PNG screenshot capture
pip install -e ".[screenshot]"
```

## MCP Client Configuration (Antigravity / Claude Desktop / Cursor)
```json
{
  "mcpServers": {
    "win-desktop": {
      "command": "python",
      "args": ["-m", "win_desktop_mcp.server"],
      "env": {
        "WIN_MCP_ALLOWLIST": "notepad,code,chrome",
        "WIN_MCP_DRY_RUN": "0"
      }
    }
  }
}
```

## Running Tests
```bash
python -m unittest discover -s tests
```

## Türkçe Özet
AI ajanlarının (Antigravity, Claude Desktop, Cursor) Windows masaüstünü güvenli şekilde yönetebilmesi için yerel Win32 API (`user32.dll`) ve JSON-RPC 2.0 ile sıfırdan geliştirilmiş, uygulama izin listesi (`WIN_MCP_ALLOWLIST`) ve `dry-run` korumalı hafif MCP sunucusu.

## License
MIT
