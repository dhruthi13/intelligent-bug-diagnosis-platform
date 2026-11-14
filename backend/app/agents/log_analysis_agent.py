from __future__ import annotations

from typing import Any, Dict

from app.agents.base_agent import BaseAgent


class LogAnalysisAgent(BaseAgent):
    name = "log-analysis-agent"

    def analyze(self, report: Dict[str, Any], **kwargs: Any) -> Dict[str, Any]:
        logs = str(report.get("error_logs", "") or "")
        stack_trace = str(report.get("stack_trace", "") or "")
        combined = "\n".join(part for part in [logs, stack_trace] if part)

        exception_names = []
        for token in ["NullPointerException", "TimeoutException", "RuntimeError", "Exception", "PoolExhaustedException"]:
            if token.lower() in combined.lower():
                exception_names.append(token)

        relevant_lines = []
        for line in combined.splitlines():
            if any(keyword in line.lower() for keyword in ["exception", "error", "traceback", "timeout", "null", "pool"]):
                relevant_lines.append(line.strip())

        return {
            "agent": self.name,
            "exception_names": exception_names,
            "relevant_lines": relevant_lines[:5],
            "summary": "Extracted stack-trace evidence and notable log lines for deeper analysis.",
        }
