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
        results = {
            "triage": self.agents["triage"].analyze(report),
            "log_analysis": self.agents["log_analysis"].analyze(report),
            "root_cause": self.agents["root_cause"].analyze(report, related_bugs=related_bugs),
            "duplicate_detection": self.agents["duplicate_detection"].analyze(report, historical_results=related_bugs),
            "remediation": self.agents["remediation"].analyze(report, historical_results=related_bugs),
        }
        return {
            "status": "ready_for_future_orchestration",
            "report": report,
            "agents": results,
        }
