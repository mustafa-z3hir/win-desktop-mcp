import unittest
from win_desktop_mcp.policy import SafetyPolicy
from win_desktop_mcp.server import handle_request


class TestWinDesktopMCP(unittest.TestCase):
    def test_allowlist_blocks_unlisted_app(self):
        policy = SafetyPolicy(allowlist=["notepad", "vscode"])
        self.assertTrue(policy.is_allowed("Untitled - Notepad"))
        self.assertFalse(policy.is_allowed("PowerShell"))
        with self.assertRaises(PermissionError):
            policy.assert_allowed("Registry Editor")

    def test_initialize_and_list_tools(self):
        policy = SafetyPolicy(dry_run=True)
        init_resp = handle_request({"jsonrpc": "2.0", "id": 1, "method": "initialize"}, policy)
        self.assertEqual(init_resp["result"]["serverInfo"]["name"], "win-desktop-mcp")

        list_resp = handle_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}, policy)
        names = [t["name"] for t in list_resp["result"]["tools"]]
        self.assertIn("list_windows", names)
        self.assertIn("type_text", names)
        self.assertIn("press_hotkey", names)

    def test_dry_run_mode(self):
        policy = SafetyPolicy(dry_run=True)
        resp = handle_request(
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {"name": "mouse_click", "arguments": {"x": 100, "y": 200}},
            },
            policy,
        )
        self.assertFalse(resp["result"].get("isError", False))
        self.assertIn('"dry_run": true', resp["result"]["content"][0]["text"])


if __name__ == "__main__":
    unittest.main()
