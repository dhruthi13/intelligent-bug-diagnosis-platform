from __future__ import annotations

import concurrent.futures
import time
from typing import Any, Callable, Dict, List

from app.agents.duplicate_detection_agent import DuplicateDetectionAgent
from app.agents.log_analysis_agent import LogAnalysisAgent
from app.agents.remediation_agent import RemediationAgent
from app.agents.root_cause_agent import RootCauseAgent
from app.agents.triage_agent import TriageAgent


class AgentOrchestrator:
    def __init__(self, rag_service: Any | None = None, agent_timeout_seconds: float | None = 15.0) -> None:
        self.rag_service = rag_service
        self.agent_timeout_seconds = agent_timeout_seconds
        self.agents = {
            "triage": TriageAgent(),
            "log_analysis": LogAnalysisAgent(),
            "root_cause": RootCauseAgent(),
            "duplicate_detection": DuplicateDetectionAgent(),
            "remediation": RemediationAgent(),
        }

    def _invoke_with_timeout(
        self,
        fn: Callable[..., Dict[str, Any]],
        *args: Any,
        timeout_seconds: float | None = None,
        **kwargs: Any,
    ) -> Dict[str, Any]:
        limit = self.agent_timeout_seconds if timeout_seconds is None else timeout_seconds
        executor = concurrent.futures.ThreadPoolExecutor(max_workers=1)
        try:
            result = executor.submit(fn, *args, **kwargs).result(timeout=limit if limit and limit > 0 else None)
        except concurrent.futures.TimeoutError as exc:
            raise TimeoutError(f"Agent execution timed out after {limit:.1f}s.") from exc
        finally:
            executor.shutdown(wait=False, cancel_futures=True)
        if not isinstance(result, dict) or not isinstance(result.get("confidence_score"), (int, float)) or not 0 <= result["confidence_score"] <= 1:
            raise ValueError("Invalid agent response or confidence.")
        return result

    def run(
        self,
        report: Dict[str, Any],
        historical_results: List[Dict[str, Any]] | None = None,
        timeout_seconds: float | None = None,
        allowed_ids=None,
    ) -> Dict[str, Any]:
        overall_start = time.perf_counter()
        if not isinstance(report, dict) or not any(
            str(report.get(field) or "").strip()
            for field in ("title", "description", "error_logs", "stack_trace")
        ):
            report = report if isinstance(report, dict) else {}
            failures = [{"agent": "input_validation", "error": "Bug report payload is empty or invalid."}]
            triage_default = {
                "severity": "medium",
                "priority": "medium",
                "affected_component": "General",
                "confidence_score": 0.0,
                "reasoning": "Input payload was empty or invalid.",
            }
            log_default = {
                "status": "insufficient_evidence",
                "exception_type": None,
                "error_message": None,
                "failure_point": {"file_name": None, "class_name": None, "method_name": None, "line_number": None},
                "affected_code_path": [],
                "confidence_score": 0.0,
            }
            root_default = {
                "agent": "root-cause-agent",
                "status": "insufficient_evidence",
                "root_cause_hypotheses": [],
                "confidence_score": 0.0,
                "explanation": "Insufficient input evidence for root cause analysis.",
                "supporting_evidence": [],
                "historical_bug_ids": [],
                "reasoning": {},
            }
            dup_default = {
                "agent": "duplicate-detection-agent",
                "status": "completed",
                "duplicate_status": "New / No Significant Match",
                "is_duplicate": False,
                "matching_bugs": [],
                "bug_id": report.get("bug_id"),
                "similarity_score": 0.0,
                "historical_resolution": None,
                "explanation": "No usable context for duplicate comparison.",
                "confidence_score": 0.0,
            }
            rem_default = {
                "agent": "remediation-agent",
                "status": "insufficient_evidence",
                "recommendations": [],
                "recommendation_description": None,
                "implementation_guidance": None,
                "supporting_historical_bugs": [],
                "evidence_type": [],
                "confidence_score": 0.0,
                "validation_steps": [],
                "explanation": "Insufficient input evidence for remediation recommendations.",
            }
            return {
                "bug_id": report.get("bug_id"),
                "triage_analysis": triage_default,
                "log_analysis": log_default,
                "root_cause_analysis": root_default,
                "duplicate_detection": dup_default,
                "remediation": rem_default,
                "analysis_status": "failed",
                "agent_failures": failures,
                "agent_timings_ms": {"total_ms": round((time.perf_counter() - overall_start) * 1000, 2)},
                "status": "failed",
                "report": report,
                "agents": {
                    "triage": triage_default,
                    "log_analysis": log_default,
                    "root_cause": root_default,
                    "duplicate_detection": dup_default,
                    "remediation": rem_default,
                },
            }

        related_bugs = list(historical_results or [])
        triage = None
        log_analysis = None
        failures = []
        timings_ms: Dict[str, float] = {}

        started = time.perf_counter()
        try:
            triage = self._invoke_with_timeout(
                self.agents["triage"].analyze,
                report,
                timeout_seconds=timeout_seconds,
            )
            if triage.get("severity") not in {"critical","high","medium","low"} or triage.get("priority") not in {"urgent","high","medium","low"} or not triage.get("affected_component"):
                raise ValueError("Malformed triage output.")
        except Exception as exc:
            failures.append({"agent": "triage", "error": str(exc)})
            triage = {
                "status": "failed",
                "severity": "medium",
                "priority": "medium",
                "affected_component": "General",
                "confidence_score": 0.0,
                "reasoning": "Triage analysis could not be completed.",
            }
        timings_ms["triage"] = round((time.perf_counter() - started) * 1000, 2)

        started = time.perf_counter()
        try:
            log_analysis = self._invoke_with_timeout(
                self.agents["log_analysis"].analyze,
                report,
                timeout_seconds=timeout_seconds,
            )
            if (not isinstance(log_analysis.get("failure_point"), dict)
                    or not isinstance(log_analysis.get("affected_code_path"), list)
                    or log_analysis.get("status") not in {"completed", "partial", "insufficient_evidence"}):
                raise ValueError("Malformed log_analysis output.")
        except Exception as exc:
            failures.append({"agent": "log_analysis", "error": str(exc)})
            log_analysis = {
                "status": "failed",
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
        timings_ms["log_analysis"] = round((time.perf_counter() - started) * 1000, 2)

        enriched_query = "\n".join(
            part for part in [
                str(report.get("title") or ""),
                str(report.get("description") or ""),
                str(triage.get("affected_component") or ""),
                str(log_analysis.get("exception_type") or ""),
                str(log_analysis.get("error_message") or ""),
                str(report.get("error_logs") or ""),
                str(report.get("stack_trace") or ""),
            ] if part.strip()
        )

        if not related_bugs and self.rag_service is not None:
            started = time.perf_counter()
            try:
                if hasattr(self.rag_service, "search_all_historical"):
                    retrieved = self.rag_service.search_all_historical(enriched_query, limit=5)
                else:
                    retrieved = self.rag_service.search(enriched_query, limit=5)
                candidates = retrieved.get("results", [])
                if not isinstance(candidates, list):
                    raise ValueError("Invalid historical result set.")
                related_bugs = candidates
            except Exception as exc:
                failures.append({"agent": "historical_retrieval", "error": str(exc)})
            timings_ms["historical_retrieval"] = round((time.perf_counter() - started) * 1000, 2)

        if self.rag_service is not None:
            started = time.perf_counter()
            try:
                scope = {"allowed_ids": allowed_ids} if allowed_ids is not None else {}
                submitted = self.rag_service.search_submitted_bugs(enriched_query, limit=5, **scope).get("results", [])
                seen = {str(item.get("bug_id")) for item in related_bugs if isinstance(item, dict)}
                for item in submitted:
                    if not isinstance(item, dict) or (allowed_ids is not None and item.get("bug_id") not in allowed_ids):
                        continue
                    item = {**item, "metadata": {**(item.get("metadata") or {}), "source": "submitted"}}
                    if str(item.get("bug_id")) != str(report.get("bug_id")) and str(item.get("bug_id")) not in seen:
                        related_bugs.append(item)
                        seen.add(str(item.get("bug_id")))
            except Exception as exc:
                failures.append({"agent": "submitted_bug_retrieval", "error": str(exc)})
            timings_ms["submitted_bug_retrieval"] = round((time.perf_counter() - started) * 1000, 2)

        def valid(item):
            try:
                return (isinstance(item, dict) and bool(item.get("bug_id")) and item["bug_id"] != report.get("bug_id")
                        and 0 <= float(item.get("similarity_score")) <= 1)
            except (TypeError, ValueError):
                return False
        related_bugs = [item for item in (related_bugs or []) if valid(item)]
        related_bugs.sort(key=lambda item: float(item.get("similarity_score", 0) or 0), reverse=True)

        root_cause = None
        duplicate = None
        remediation = None

        started = time.perf_counter()
        try:
            root_cause = self._invoke_with_timeout(
                self.agents["root_cause"].analyze,
                report,
                related_bugs,
                timeout_seconds=timeout_seconds,
                triage=triage,
                log_analysis=log_analysis,
            )
            if (not isinstance(root_cause.get("root_cause_hypotheses"), list)
                    or root_cause.get("status") not in {"completed", "partial", "insufficient_evidence"}
                    or any(not isinstance(item, dict) or not item.get("hypothesis") for item in root_cause["root_cause_hypotheses"])):
                raise ValueError("Malformed root_cause output.")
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
        timings_ms["root_cause"] = round((time.perf_counter() - started) * 1000, 2)

        started = time.perf_counter()
        try:
            duplicate = self._invoke_with_timeout(
                self.agents["duplicate_detection"].analyze,
                report,
                related_bugs,
                timeout_seconds=timeout_seconds,
                triage=triage,
                log_analysis=log_analysis,
            )
            if (not isinstance(duplicate.get("matching_bugs"), list)
                    or duplicate.get("status") not in {"completed", "partial", "insufficient_evidence"}
                    or any(not isinstance(item, dict) or not item.get("bug_id") for item in duplicate["matching_bugs"])):
                raise ValueError("Malformed duplicate output.")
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
        timings_ms["duplicate_detection"] = round((time.perf_counter() - started) * 1000, 2)

        started = time.perf_counter()
        try:
            remediation = self._invoke_with_timeout(
                self.agents["remediation"].analyze,
                report,
                related_bugs,
                timeout_seconds=timeout_seconds,
                triage=triage,
                log_analysis=log_analysis,
                root_cause=root_cause,
                duplicate=duplicate,
            )
            if (not isinstance(remediation.get("recommendations"), list)
                    or remediation.get("status") not in {"completed", "partial", "insufficient_evidence"}
                    or any(not isinstance(item, dict) or not item.get("recommendation_description") for item in remediation["recommendations"])):
                raise ValueError("Malformed remediation output.")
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
        timings_ms["remediation"] = round((time.perf_counter() - started) * 1000, 2)
        timings_ms["total_ms"] = round((time.perf_counter() - overall_start) * 1000, 2)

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
            "agent_timings_ms": timings_ms,
            "status": "ready_for_milestone_3" if status == "completed" else status,
            "report": report,
            "agents": results,
        }
