import json
import unittest
from win_desktop_mcp.policy import SafetyPolicy
from win_desktop_mcp.server import handle_request


class TestWinDesktopMCPv2(unittest.TestCase):
    def test_allowlist_and_blocklist(self):
        policy = SafetyPolicy(allowlist=["notepad", "chrome"], blocklist=["incognito"])
        self.assertTrue(policy.is_allowed("GitHub - Google Chrome"))
        self.assertFalse(policy.is_allowed("Incognito - Google Chrome"))
        self.assertFalse(policy.is_allowed("PowerShell"))
        with self.assertRaises(PermissionError):
            policy.assert_allowed("Registry Editor")

    def test_initialize_and_23_tools(self):
        policy = SafetyPolicy(dry_run=True)
        init_resp = handle_request({"jsonrpc": "2.0", "id": 1, "method": "initialize"}, policy)
        self.assertEqual(init_resp["result"]["serverInfo"]["version"], "2.0.0")

        list_resp = handle_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}, policy)
        names = [t["name"] for t in list_resp["result"]["tools"]]
        for expected in ["doctor", "list_screens", "list_windows", "ui_tree", "find_element", "mouse_drag", "mouse_scroll", "batch"]:
            self.assertIn(expected, names)

    def test_batch_execution_in_dry_run(self):
        policy = SafetyPolicy(dry_run=True)
        resp = handle_request(
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {
                    "name": "batch",
                    "arguments": {
                        "steps": [
                            {"tool": "mouse_click", "arguments": {"x": 100, "y": 200}},
                            {"tool": "type_text", "arguments": {"text": "Merhaba Dünya"}},
                            {"tool": "press_hotkey", "arguments": {"combo": "ctrl+t"}},
                        ]
                    },
                },
            },
            policy,
        )
        self.assertFalse(resp["result"].get("isError", False))
        payload = json.loads(resp["result"]["content"][0]["text"])
        self.assertEqual(payload["steps_executed"], 3)
        self.assertTrue(all(r["ok"] for r in payload["results"]))


if __name__ == "__main__":
    unittest.main()
