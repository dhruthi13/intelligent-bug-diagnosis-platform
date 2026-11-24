from __future__ import annotations

from typing import Any, Dict, List

from app.agents.duplicate_detection_agent import DuplicateDetectionAgent
from app.agents.log_analysis_agent import LogAnalysisAgent
from app.agents.remediation_agent import RemediationAgent
from app.agents.root_cause_agent import RootCauseAgent
from app.agents.triage_agent import TriageAgent


class AgentOrchestrator:
    def __init__(self) -> None:
        self.agents = {
            "triage": TriageAgent(),
            "log_analysis": LogAnalysisAgent(),
            "root_cause": RootCauseAgent(),
            "duplicate_detection": DuplicateDetectionAgent(),
            "remediation": RemediationAgent(),
        }

    def run(self, report: Dict[str, Any], historical_results: List[Dict[str, Any]] | None = None) -> Dict[str, Any]:
        related_bugs = historical_results or []
        triage = None
        log_analysis = None
        failures = []

        try:
            triage = self.agents["triage"].analyze(report)
        except Exception as exc:
            failures.append({"agent": "triage", "error": str(exc)})
            triage = {
                "severity": "medium",
                "priority": "medium",
                "affected_component": "General",
                "confidence_score": 0.0,
                "reasoning": "Triage analysis could not be completed.",
            }

        try:
            log_analysis = self.agents["log_analysis"].analyze(report)
        except Exception as exc:
            failures.append({"agent": "log_analysis", "error": str(exc)})
            log_analysis = {
                "exception_type": None,
                "error_message": None,
                "failure_point": {
                    "file_name": None,
                    "class_name": None,
                    "method_name": None,
                    "line_number": None,
                },
                "affected_code_path": [],
                "confidence_score": 0.0,
            }

        status = "failed" if len(failures) == 2 else ("partial" if failures else "completed")
        results = {
            "triage": triage,
            "log_analysis": log_analysis,
        }
        return {
            "bug_id": report.get("bug_id"),
            "triage_analysis": triage,
            "log_analysis": log_analysis,
            "analysis_status": status,
            "agent_failures": failures,
            "status": "ready_for_milestone_3" if status == "completed" else status,
            "report": report,
            "agents": results,
        }
