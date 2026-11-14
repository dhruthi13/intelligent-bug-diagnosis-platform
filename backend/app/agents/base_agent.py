from __future__ import annotations

from typing import Any, Dict


class BaseAgent:
    """Shared interface for all diagnosis agents."""

    name: str = "base-agent"

    def analyze(self, report: Dict[str, Any], **kwargs: Any) -> Dict[str, Any]:
        raise NotImplementedError(f"{self.name} must implement analyze().")
