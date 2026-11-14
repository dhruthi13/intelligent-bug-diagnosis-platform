from __future__ import annotations

from typing import Any, Dict, List

from app.agents.base_agent import BaseAgent


class RootCauseAgent(BaseAgent):
    name = "root-cause-agent"

    def analyze(self, report: Dict[str, Any], related_bugs: List[Dict[str, Any]] | None = None, **kwargs: Any) -> Dict[str, Any]:
        related_bugs = related_bugs or []
        combined = f"{report.get('title', '')} {report.get('description', '')} {report.get('error_logs', '')}".lower()

        likely_causes = []
        if "null" in combined or "pointer" in combined:
            likely_causes.append("Missing null guard or stale object reference")
        if "retry" in combined or "timeout" in combined:
            likely_causes.append("Retry logic or timeout handling issue")
        if "pool" in combined or "connection" in combined:
            likely_causes.append("Resource lifecycle or connection pool exhaustion")
        if "memory" in combined or "tab" in combined:
            likely_causes.append("State cleanup or memory retention issue")

        if not likely_causes and related_bugs:
            likely_causes.append("Pattern matches historical defects with a related symptom profile")
        if not likely_causes:
            likely_causes.append("Issue requires a deeper code-path review with additional evidence")

        return {
            "agent": self.name,
            "likely_causes": likely_causes,
            "related_history_count": len(related_bugs),
            "summary": "Root-cause candidates were inferred from error signatures and similar historical patterns.",
        }
