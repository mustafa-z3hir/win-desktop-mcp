# win-desktop-mcp (v2.0)

A full-featured, zero-core-dependency **Windows Desktop Control MCP (Model Context Protocol)** server written in Python using native **Win32 API (`user32.dll` / `psapi.dll`)**, **Windows UI Automation**, and stdio **JSON-RPC 2.0**. Built for AI agents (Antigravity, Claude Desktop, Cursor, Windsurf) with per-app allowlists/blocklists, dry-run mode, batch execution, and JSONL audit logging.

## 23 Built-In Tools
| Category | Tools |
| :--- | :--- |
| **Window & Display** | `list_windows`, `list_screens`, `focus_window`, `minimize_window`, `maximize_window`, `move_window`, `close_window`, `wait_for_window`, `launch_app` |
| **UI Automation** | `ui_tree` (live accessibility tree with click centers), `find_element` (search by name/type) |
| **Input & Pointer** | `mouse_click` (left/right/middle/double), `mouse_drag`, `mouse_scroll`, `cursor_position`, `type_text` (full Unicode/Turkish), `press_hotkey` |
| **Clipboard & Vision** | `clipboard_get`, `clipboard_set`, `capture_screenshot` (full screen or window-cropped PNG/base64) |
| **Workflow & Health** | `batch` (multi-step atomic execution), `pause`, `doctor` (environment & policy diagnostics) |

## Safety & Governance
- `WIN_MCP_ALLOWLIST`: Comma-separated allowed app/window substrings (e.g. `chrome,code,notepad`)
- `WIN_MCP_BLOCKLIST`: Comma-separated denied app/window substrings (e.g. `regedit,1password`)
- `WIN_MCP_DRY_RUN=1`: Simulates all mutating actions without touching your desktop
- `WIN_MCP_AUDIT_LOG`: Optional path to a JSONL file recording every agent action with timestamps

## Installation
```bash
pip install -e .
# Optional PNG screenshot support:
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
        "WIN_MCP_ALLOWLIST": "chrome,code,notepad,explorer",
        "WIN_MCP_BLOCKLIST": "regedit,taskmgr",
        "WIN_MCP_DRY_RUN": "0"
      }
    }
  }
}
```

## Tests
```bash
python -m unittest discover -s tests -v
```

## Türkçe Özet
AI ajanlarının (Antigravity, Claude Desktop, Cursor) Windows masaüstünü güvenli şekilde yönetmesi için yerel Win32 API + Windows UI Automation ile geliştirilmiş **23 araçlı** MCP sunucusu: pencere yönetimi, çoklu monitör tespiti, UI erişilebilirlik ağacı (`ui_tree`), eleman bulma, fare sürükleme/kaydırma, Türkçe Unicode yazma, toplu işlem (`batch`), izin/yasak listesi ve JSONL denetim kaydı destekler.

## License
MIT
