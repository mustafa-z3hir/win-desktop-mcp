"""Stdio JSON-RPC 2.0 Model Context Protocol (MCP) server for Windows desktop control."""

from __future__ import annotations

import json
import sys
import time
from typing import Any

from . import __version__
from .policy import SafetyPolicy
from . import win32_ops as ops

TOOLS: list[dict[str, Any]] = [
    {"name": "doctor", "description": "Check win-desktop-mcp environment health, monitors, Pillow support, and safety policy.", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "list_screens", "description": "List all connected physical displays with resolution, position, and primary flag.", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "list_windows", "description": "List visible top-level windows with HWND, title, process app name, PID, state, and coordinates.", "inputSchema": {"type": "object", "properties": {"query": {"type": "string", "default": ""}}}},
    {"name": "focus_window", "description": "Restore and focus a window by title/app substring or HWND.", "inputSchema": {"type": "object", "properties": {"title": {"type": "string"}, "hwnd": {"type": "integer"}}}},
    {"name": "minimize_window", "description": "Minimize a window by title substring or HWND.", "inputSchema": {"type": "object", "properties": {"title": {"type": "string"}, "hwnd": {"type": "integer"}}}},
    {"name": "maximize_window", "description": "Maximize a window by title substring or HWND.", "inputSchema": {"type": "object", "properties": {"title": {"type": "string"}, "hwnd": {"type": "integer"}}}},
    {"name": "move_window", "description": "Move and resize a window.", "inputSchema": {"type": "object", "properties": {"title": {"type": "string"}, "hwnd": {"type": "integer"}, "x": {"type": "integer"}, "y": {"type": "integer"}, "width": {"type": "integer"}, "height": {"type": "integer"}}, "required": ["x", "y", "width", "height"]}},
    {"name": "close_window", "description": "Gracefully send WM_CLOSE to a window.", "inputSchema": {"type": "object", "properties": {"title": {"type": "string"}, "hwnd": {"type": "integer"}}}},
    {"name": "wait_for_window", "description": "Wait until a window matching title/app substring appears or timeout expires.", "inputSchema": {"type": "object", "properties": {"title": {"type": "string"}, "timeout_ms": {"type": "integer", "default": 5000}}, "required": ["title"]}},
    {"name": "ui_tree", "description": "Inspect the Windows UI Automation accessibility tree of the active or matching window, returning clickable centers (cx, cy).", "inputSchema": {"type": "object", "properties": {"window": {"type": "string"}, "hwnd": {"type": "integer"}, "query": {"type": "string", "default": ""}, "max_items": {"type": "integer", "default": 60}}}},
    {"name": "find_element", "description": "Find UI Automation elements matching a name or control type (Button, Edit, TabItem, etc.) with click coordinates.", "inputSchema": {"type": "object", "properties": {"query": {"type": "string"}, "window": {"type": "string"}, "hwnd": {"type": "integer"}}, "required": ["query"]}},
    {"name": "cursor_position", "description": "Return current mouse cursor (x, y) coordinates and window handle beneath it.", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "mouse_click", "description": "Click at (x, y) with left/right/middle button; optionally focus a target window first.", "inputSchema": {"type": "object", "properties": {"x": {"type": "integer"}, "y": {"type": "integer"}, "button": {"type": "string", "enum": ["left", "right", "middle"], "default": "left"}, "double": {"type": "boolean", "default": False}, "window": {"type": "string"}}, "required": ["x", "y"]}},
    {"name": "mouse_drag", "description": "Smoothly drag from (x1, y1) to (x2, y2).", "inputSchema": {"type": "object", "properties": {"x1": {"type": "integer"}, "y1": {"type": "integer"}, "x2": {"type": "integer"}, "y2": {"type": "integer"}, "steps": {"type": "integer", "default": 12}, "duration_ms": {"type": "integer", "default": 250}}, "required": ["x1", "y1", "x2", "y2"]}},
    {"name": "mouse_scroll", "description": "Scroll mouse wheel (positive=up, negative=down) at optional (x, y).", "inputSchema": {"type": "object", "properties": {"delta": {"type": "integer"}, "x": {"type": "integer"}, "y": {"type": "integer"}}, "required": ["delta"]}},
    {"name": "type_text", "description": "Type Unicode text (including Turkish characters) into the active or specified window.", "inputSchema": {"type": "object", "properties": {"text": {"type": "string"}, "window": {"type": "string"}, "delay_ms": {"type": "integer", "default": 0}}, "required": ["text"]}},
    {"name": "press_hotkey", "description": "Send a key or chord (e.g. 'ctrl+t', 'ctrl+c', 'alt+tab', 'enter', 'f5') to active or specified window.", "inputSchema": {"type": "object", "properties": {"combo": {"type": "string"}, "window": {"type": "string"}, "repeat": {"type": "integer", "default": 1}}, "required": ["combo"]}},
    {"name": "clipboard_get", "description": "Read plain text from the Windows clipboard.", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "clipboard_set", "description": "Write plain text to the Windows clipboard.", "inputSchema": {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]}},
    {"name": "capture_screenshot", "description": "Capture full screen or a specific window to PNG file or base64 (requires Pillow).", "inputSchema": {"type": "object", "properties": {"output_path": {"type": "string"}, "window": {"type": "string"}}}},
    {"name": "launch_app", "description": "Launch an executable allowed by WIN_MCP_ALLOWLIST.", "inputSchema": {"type": "object", "properties": {"command": {"type": "string"}, "args": {"type": "array", "items": {"type": "string"}}}, "required": ["command"]}},
    {"name": "pause", "description": "Wait for a bounded number of milliseconds (max 10000) between UI steps.", "inputSchema": {"type": "object", "properties": {"ms": {"type": "integer", "default": 300}}, "required": ["ms"]}},
    {"name": "batch", "description": "Execute a sequence of win-desktop-mcp tool calls in one round-trip.", "inputSchema": {"type": "object", "properties": {"steps": {"type": "array", "items": {"type": "object", "properties": {"tool": {"type": "string"}, "arguments": {"type": "object"}}, "required": ["tool"]}}, "stop_on_error": {"type": "boolean", "default": True}}, "required": ["steps"]}},
]


def _resolve_target_window(args: dict[str, Any], policy: SafetyPolicy, key: str = "title") -> tuple[int, str]:
    hwnd = args.get("hwnd")
    title = args.get(key) or args.get("title") or ""
    if hwnd is None:
        win = ops.find_window(title)
        if not win:
            raise LookupError(f"No visible window matching '{title}'.")
        hwnd = win["hwnd"]
        title = win["title"]
    policy.assert_allowed(title or str(hwnd))
    return int(hwnd), title


def _maybe_focus(args: dict[str, Any], policy: SafetyPolicy) -> None:
    if args.get("window"):
        hwnd, _ = _resolve_target_window(args, policy, key="window")
        ops.focus_window(hwnd)
        time.sleep(0.08)


def dispatch_tool(name: str, args: dict[str, Any], policy: SafetyPolicy) -> Any:
    # Read-only tools (allowed even in dry_run)
    if name == "doctor":
        info = ops.doctor_info()
        info["policy"] = {"allowlist": policy.allowlist, "blocklist": policy.blocklist, "dry_run": policy.dry_run}
        return info
    if name == "list_screens":
        return ops.list_screens()
    if name == "list_windows":
        return ops.list_windows(args.get("query", ""))
    if name == "cursor_position":
        return ops.cursor_position()
    if name == "clipboard_get":
        return {"text": ops.clipboard_get()}
    if name == "wait_for_window":
        w = ops.wait_for_window(args["title"], int(args.get("timeout_ms", 5000)))
        return {"found": bool(w), "window": w}
    if name in ("ui_tree", "find_element"):
        hwnd = args.get("hwnd")
        if hwnd is None and args.get("window"):
            w = ops.find_window(args["window"])
            if not w:
                raise LookupError(f"No visible window matching '{args['window']}'.")
            hwnd = w["hwnd"]
        q = args.get("query", "")
        limit = int(args.get("max_items", 60))
        return ops.ui_tree(hwnd=hwnd, query=q, max_items=limit)
    if name == "pause":
        ms = max(0, min(10000, int(args.get("ms", 300))))
        time.sleep(ms / 1000.0)
        return {"paused_ms": ms}
    if name == "batch":
        out = []
        stop = bool(args.get("stop_on_error", True))
        for idx, step in enumerate(args.get("steps", [])):
            tname = step.get("tool", "")
            targs = step.get("arguments", {}) or {}
            if tname == "batch":
                raise ValueError("Nested batch calls are not allowed.")
            try:
                res = dispatch_tool(tname, targs, policy)
                out.append({"step": idx, "tool": tname, "ok": True, "result": res})
            except Exception as exc:
                out.append({"step": idx, "tool": tname, "ok": False, "error": str(exc)})
                if stop:
                    break
        return {"steps_executed": len(out), "results": out}

    # Mutating tools respect dry_run
    if policy.dry_run:
        return {"dry_run": True, "tool": name, "arguments": args}

    if name == "focus_window":
        hwnd, title = _resolve_target_window(args, policy)
        return {"focused": ops.focus_window(hwnd), "hwnd": hwnd, "title": title}
    if name == "minimize_window":
        hwnd, title = _resolve_target_window(args, policy)
        return {"minimized": ops.minimize_window(hwnd), "hwnd": hwnd, "title": title}
    if name == "maximize_window":
        hwnd, title = _resolve_target_window(args, policy)
        return {"maximized": ops.maximize_window(hwnd), "hwnd": hwnd, "title": title}
    if name == "move_window":
        hwnd, title = _resolve_target_window(args, policy)
        ok = ops.move_window(hwnd, args["x"], args["y"], args["width"], args["height"])
        return {"moved": ok, "hwnd": hwnd, "title": title}
    if name == "close_window":
        hwnd, title = _resolve_target_window(args, policy)
        return {"closed": ops.close_window(hwnd), "hwnd": hwnd, "title": title}
    if name == "mouse_click":
        _maybe_focus(args, policy)
        ops.mouse_click(args["x"], args["y"], args.get("button", "left"), bool(args.get("double", False)))
        return {"clicked": True, "x": args["x"], "y": args["y"]}
    if name == "mouse_drag":
        ops.mouse_drag(args["x1"], args["y1"], args["x2"], args["y2"], int(args.get("steps", 12)), int(args.get("duration_ms", 250)))
        return {"dragged": True}
    if name == "mouse_scroll":
        ops.mouse_scroll(int(args["delta"]), args.get("x"), args.get("y"))
        return {"scrolled": int(args["delta"])}
    if name == "type_text":
        _maybe_focus(args, policy)
        ops.type_text(args["text"], int(args.get("delay_ms", 0)))
        return {"typed_chars": len(args["text"])}
    if name == "press_hotkey":
        _maybe_focus(args, policy)
        ops.press_hotkey(args["combo"], int(args.get("repeat", 1)))
        return {"hotkey": args["combo"], "repeat": int(args.get("repeat", 1))}
    if name == "clipboard_set":
        ops.clipboard_set(args["text"])
        return {"clipboard_len": len(args["text"])}
    if name == "capture_screenshot":
        bbox = None
        if args.get("window"):
            w = ops.find_window(args["window"])
            if not w:
                raise LookupError(f"No visible window matching '{args['window']}'.")
            bbox = (w["x"], w["y"], w["x"] + w["width"], w["y"] + w["height"])
        return ops.capture_screenshot(args.get("output_path"), bbox=bbox)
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
    if method == "notifications/initialized" or (req_id is None and method.startswith("notifications/")):
        return None
    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}
    if method == "tools/call":
        params = req.get("params", {})
        tool_name = params.get("name", "")
        tool_args = params.get("arguments", {}) or {}
        try:
            data = dispatch_tool(tool_name, tool_args, policy)
            policy.log_action(tool_name, tool_args, True)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False, indent=2)}]},
            }
        except Exception as exc:
            policy.log_action(tool_name, tool_args, False, str(exc))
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
    if hasattr(sys.stdin, "reconfigure"):
        sys.stdin.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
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
