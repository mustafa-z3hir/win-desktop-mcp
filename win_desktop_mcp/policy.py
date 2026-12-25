"""Safety policy, allowlist/blocklist, dry-run mode, and JSONL audit logging."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


@dataclass
class SafetyPolicy:
    """Enforces optional per-app allowlist, blocklist, dry-run, and audit trail."""

    allowlist: list[str] = field(default_factory=list)
    blocklist: list[str] = field(default_factory=list)
    dry_run: bool = False
    audit_log_path: str = ""

    @classmethod
    def from_env(cls) -> "SafetyPolicy":
        raw_allow = os.getenv("WIN_MCP_ALLOWLIST", "").strip()
        raw_block = os.getenv("WIN_MCP_BLOCKLIST", "").strip()
        allow = [x.strip().lower() for x in raw_allow.split(",") if x.strip()]
        block = [x.strip().lower() for x in raw_block.split(",") if x.strip()]
        dry = os.getenv("WIN_MCP_DRY_RUN", "0").strip().lower() in {"1", "true", "yes"}
        audit = os.getenv("WIN_MCP_AUDIT_LOG", "").strip()
        return cls(allowlist=allow, blocklist=block, dry_run=dry, audit_log_path=audit)

    def is_allowed(self, title_or_app: str) -> bool:
        low = title_or_app.lower()
        if any(token in low for token in self.blocklist):
            return False
        if not self.allowlist:
            return True
        return any(token in low for token in self.allowlist)

    def assert_allowed(self, title_or_app: str) -> None:
        if not self.is_allowed(title_or_app):
            raise PermissionError(
                f"Blocked by safety policy: '{title_or_app}' (allowlist={self.allowlist}, blocklist={self.blocklist})"
            )

    def log_action(self, tool: str, args: dict[str, Any], ok: bool, detail: str = "") -> None:
        if not self.audit_log_path:
            return
        try:
            entry = {
                "ts": datetime.now(timezone.utc).isoformat(),
                "tool": tool,
                "args": args,
                "ok": ok,
                "dry_run": self.dry_run,
                "detail": detail[:240],
            }
            p = Path(self.audit_log_path)
            p.parent.mkdir(parents=True, exist_ok=True)
            with p.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
        except Exception:
            pass
