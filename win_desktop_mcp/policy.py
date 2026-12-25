"""Safety policy and per-app allowlist for win-desktop-mcp."""

from __future__ import annotations

import os
from dataclasses import dataclass, field


@dataclass
class SafetyPolicy:
    """Enforces optional per-app allowlist and dry-run protection."""

    allowlist: list[str] = field(default_factory=list)
    dry_run: bool = False

    @classmethod
    def from_env(cls) -> "SafetyPolicy":
        raw = os.getenv("WIN_MCP_ALLOWLIST", "").strip()
        items = [x.strip().lower() for x in raw.split(",") if x.strip()]
        dry = os.getenv("WIN_MCP_DRY_RUN", "0").strip().lower() in {"1", "true", "yes"}
        return cls(allowlist=items, dry_run=dry)

    def is_allowed(self, title_or_app: str) -> bool:
        if not self.allowlist:
            return True
        low = title_or_app.lower()
        return any(token in low for token in self.allowlist)

    def assert_allowed(self, title_or_app: str) -> None:
        if not self.is_allowed(title_or_app):
            raise PermissionError(
                f"Blocked by WIN_MCP_ALLOWLIST: '{title_or_app}' is not in {self.allowlist}"
            )
