"""Stdio JSON-RPC 2.0 Model Context Protocol (MCP) server for Windows desktop control."""

from __future__ import annotations

import json
import sys
from typing import Any

from . import __version__
from .policy import SafetyPolicy
from . import win32_ops as ops

TOOLS: list[dict[str, Any]] = [
    {
        "name": "list_windows",
        "description": "List all visible top-level Windows desktop windows with HWND, title, active state, and coordinates.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "focus_window",
        "description": "Bring a window matching title substring or HWND to the foreground.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "title": {"type": "string", "description": "Case-insensitive window title substring"},
                "hwnd": {"type": "integer", "description": "Optional explicit window handle"},
            },
        },
    },
    {
        "name": "move_window",
        "description": "Move and resize a window by HWND or title substring.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "hwnd": {"type": "integer"},
                "x": {"type": "integer"},
                "y": {"type": "integer"},
                "width": {"type": "integer"},
                "height": {"type": "integer"},
            },
            "required": ["x", "y", "width", "height"],
        },
    },
    {
        "name": "close_window",
        "description": "Send WM_CLOSE gracefully to a window matching title or HWND.",
        "inputSchema": {
            "type": "object",
            "properties": {"title": {"type": "string"}, "hwnd": {"type": "integer"}},
        },
    },
    {
        "name": "mouse_click",
        "description": "Click at screen coordinates (x, y) using left or right button.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "x": {"type": "integer"},
                "y": {"type": "integer"},
                "button": {"type": "string", "enum": ["left", "right"], "default": "left"},
                "double": {"type": "boolean", "default": False},
            },
            "required": ["x", "y"],
        },
    },
    {
        "name": "type_text",
        "description": "Type Unicode text (supports Turkish and international characters) into the active window.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string"},
                "delay_ms": {"type": "integer", "default": 0},
            },
            "required": ["text"],
        },
    },
    {
        "name": "press_hotkey",
        "description": "Press a keyboard shortcut such as 'ctrl+c', 'ctrl+v', 'alt+tab', or 'ctrl+shift+s'.",
        "inputSchema": {
            "type": "object",
            "properties": {"combo": {"type": "string"}},
            "required": ["combo"],
        },
    },
    {
        "name": "clipboard_get",
        "description": "Read current plain-text content from the Windows clipboard.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "clipboard_set",
        "description": "Write plain-text content to the Windows clipboard.",
        "inputSchema": {
            "type": "object",
            "properties": {"text": {"type": "string"}},
            "required": ["text"],
        },
    },
    {
        "name": "capture_screenshot",
        "description": "Capture the desktop screen to a PNG file (requires optional Pillow).",
        "inputSchema": {
            "type": "object",
            "properties": {"output_path": {"type": "string"}},
            "required": ["output_path"],
        },
    },
    {
        "name": "launch_app",
        "description": "Launch an executable (subject to WIN_MCP_ALLOWLIST if configured).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "command": {"type": "string"},
                "args": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["command"],
        },
    },
]


def _resolve_target_window(args: dict[str, Any], policy: SafetyPolicy) -> tuple[int, str]:
    hwnd = args.get("hwnd")
    title = args.get("title", "")
    if hwnd is None:
        win = ops.find_window(title)
        if not win:
            raise LookupError(f"No visible window matching '{title}'.")
        hwnd = win["hwnd"]
        title = win["title"]
    policy.assert_allowed(title or str(hwnd))
    return int(hwnd), title


def dispatch_tool(name: str, args: dict[str, Any], policy: SafetyPolicy) -> Any:
    if name == "list_windows":
        return ops.list_windows()
    if name == "clipboard_get":
        return {"text": ops.clipboard_get()}

    if policy.dry_run:
        return {"dry_run": True, "tool": name, "arguments": args}

    if name == "focus_window":
        hwnd, title = _resolve_target_window(args, policy)
        return {"focused": ops.focus_window(hwnd), "hwnd": hwnd, "title": title}
    if name == "move_window":
        hwnd, title = _resolve_target_window(args, policy)
        ok = ops.move_window(hwnd, args["x"], args["y"], args["width"], args["height"])
        return {"moved": ok, "hwnd": hwnd, "title": title}
    if name == "close_window":
        hwnd, title = _resolve_target_window(args, policy)
        return {"closed": ops.close_window(hwnd), "hwnd": hwnd, "title": title}
    if name == "mouse_click":
        ops.mouse_click(args["x"], args["y"], args.get("button", "left"), bool(args.get("double", False)))
        return {"clicked": True, "x": args["x"], "y": args["y"]}
    if name == "type_text":
        ops.type_text(args["text"], int(args.get("delay_ms", 0)))
        return {"typed_chars": len(args["text"])}
    if name == "press_hotkey":
        ops.press_hotkey(args["combo"])
        return {"hotkey": args["combo"]}
    if name == "clipboard_set":
        ops.clipboard_set(args["text"])
        return {"clipboard_len": len(args["text"])}
    if name == "capture_screenshot":
        path = ops.capture_screenshot(args["output_path"])
        return {"saved": path}
    if name == "launch_app":
        policy.assert_allowed(args["command"])
        pid = ops.launch_app(args["command"], args.get("args"))
        return {"launched": args["command"], "pid": pid}

    raise ValueError(f"Unknown tool: {name}")


def handle_request(req: dict[str, Any], policy: SafetyPolicy) -> dict[str, Any] | None:
    method = req.get("method")
    req_id = req.get("id")

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "win-desktop-mcp", "version": __version__},
            },
        }
    if method == "notifications/initialized":
        return None
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}
    if method == "tools/call":
        params = req.get("params", {})
        tool_name = params.get("name", "")
        tool_args = params.get("arguments", {}) or {}
        try:
            data = dispatch_tool(tool_name, tool_args, policy)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False, indent=2)}]},
            }
        except Exception as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"isError": True, "content": [{"type": "text", "text": f"Error: {exc}"}]},
            }

    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def main() -> None:
    policy = SafetyPolicy.from_env()
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            continue
        resp = handle_request(req, policy)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
