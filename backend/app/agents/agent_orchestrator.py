from __future__ import annotations

from typing import Any, Dict, List

from app.agents.duplicate_detection_agent import DuplicateDetectionAgent
from app.agents.log_analysis_agent import LogAnalysisAgent
from app.agents.remediation_agent import RemediationAgent
from app.agents.root_cause_agent import RootCauseAgent
from app.agents.triage_agent import TriageAgent


class AgentOrchestrator:
    def __init__(self, rag_service: Any | None = None) -> None:
        self.rag_service = rag_service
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

        if not related_bugs and self.rag_service is not None:
            try:
                query = "\n".join([
                    str(report.get("title") or ""),
                    str(report.get("description") or ""),
                    str(report.get("error_logs") or ""),
                    str(report.get("stack_trace") or ""),
                ])
                retrieved = self.rag_service.search(query, limit=5)
                related_bugs = retrieved.get("results", [])
            except Exception as exc:
                failures.append({"agent": "historical_retrieval", "error": str(exc)})
        if self.rag_service is not None:
            try:
                query = "\n".join([
                    str(report.get("title") or ""),
                    str(report.get("description") or ""),
                    str(report.get("error_logs") or ""),
                    str(report.get("stack_trace") or ""),
                ])
                submitted = self.rag_service.search_submitted_bugs(query, limit=5).get("results", [])
                seen = {str(item.get("bug_id")) for item in related_bugs}
                for item in submitted:
                    if str(item.get("bug_id")) != str(report.get("bug_id")) and str(item.get("bug_id")) not in seen:
                        related_bugs.append(item)
                        seen.add(str(item.get("bug_id")))
            except Exception as exc:
                failures.append({"agent": "submitted_bug_retrieval", "error": str(exc)})

        root_cause = None
        duplicate = None
        remediation = None

        try:
            root_cause = self.agents["root_cause"].analyze(
                report,
                related_bugs,
                triage=triage,
                log_analysis=log_analysis,
            )
        except Exception as exc:
            failures.append({"agent": "root_cause", "error": str(exc)})
            root_cause = {
                "agent": "root-cause-agent",
                "status": "failed",
                "root_cause_hypotheses": [],
                "confidence_score": 0.0,
                "explanation": "Root cause analysis could not be completed.",
                "supporting_evidence": [],
                "historical_bug_ids": [],
                "reasoning": {},
            }

        try:
            duplicate = self.agents["duplicate_detection"].analyze(report, related_bugs)
        except Exception as exc:
            failures.append({"agent": "duplicate_detection", "error": str(exc)})
            duplicate = {
                "agent": "duplicate-detection-agent",
                "status": "failed",
                "duplicate_status": "New / No Significant Match",
                "is_duplicate": False,
                "matching_bugs": [],
                "bug_id": report.get("bug_id"),
                "similarity_score": 0.0,
                "historical_resolution": None,
                "explanation": "Duplicate detection could not be completed.",
                "confidence_score": 0.0,
            }

        try:
            remediation = self.agents["remediation"].analyze(
                report,
                related_bugs,
                triage=triage,
                log_analysis=log_analysis,
                root_cause=root_cause,
                duplicate=duplicate,
            )
        except Exception as exc:
            failures.append({"agent": "remediation", "error": str(exc)})
            remediation = {
                "agent": "remediation-agent",
                "status": "failed",
                "recommendations": [],
                "recommendation_description": None,
                "implementation_guidance": None,
                "supporting_historical_bugs": [],
                "evidence_type": [],
                "confidence_score": 0.0,
                "validation_steps": [],
                "explanation": "Remediation analysis could not be completed.",
            }

        core_failure_names = {
            item["agent"] for item in failures
            if item["agent"] in {"triage", "log_analysis", "root_cause", "duplicate_detection", "remediation"}
        }
        status = "failed" if len(core_failure_names) == 5 else ("partial" if failures or core_failure_names else "completed")
        results = {
            "triage": triage,
            "log_analysis": log_analysis,
            "root_cause": root_cause,
            "duplicate_detection": duplicate,
            "remediation": remediation,
        }
        return {
            "bug_id": report.get("bug_id"),
            "triage_analysis": triage,
            "log_analysis": log_analysis,
            "root_cause_analysis": root_cause,
            "duplicate_detection": duplicate,
            "remediation": remediation,
            "analysis_status": status,
            "agent_failures": failures,
            "status": "ready_for_milestone_3" if status == "completed" else status,
            "report": report,
            "agents": results,
        }
