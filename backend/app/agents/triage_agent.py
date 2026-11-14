from __future__ import annotations

from typing import Any, Dict

from app.agents.base_agent import BaseAgent


class TriageAgent(BaseAgent):
    name = "triage-agent"

    def analyze(self, report: Dict[str, Any], **kwargs: Any) -> Dict[str, Any]:
        title = str(report.get("title", "")).lower()
        description = str(report.get("description", "")).lower()
        combined = f"{title} {description}"

        if any(word in combined for word in ["crash", "hang", "exception", "failure", "null"]):
            bug_type = "runtime_failure"
        elif any(word in combined for word in ["timeout", "retry", "connection", "pool"]):
            bug_type = "performance_or_timeout"
        elif any(word in combined for word in ["login", "auth", "token"]):
            bug_type = "authentication"
        else:
            bug_type = "general_defect"

        severity = str(report.get("severity", "medium")).lower()
        priority = str(report.get("priority", "medium")).lower()
        return {
            "agent": self.name,
            "bug_type": bug_type,
            "severity": severity,
            "priority": priority,
            "summary": f"Classified as {bug_type} with {severity} severity.",
        }
