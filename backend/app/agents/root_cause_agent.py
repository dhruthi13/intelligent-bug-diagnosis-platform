from __future__ import annotations

from typing import Any, Dict, List

from app.agents.base_agent import BaseAgent


class RootCauseAgent(BaseAgent):
    name = "root-cause-agent"

    def analyze(self, report: Dict[str, Any], related_bugs: List[Dict[str, Any]] | None = None, **kwargs: Any) -> Dict[str, Any]:
        related_bugs = related_bugs or []
        triage = kwargs.get("triage") or {}
        log_analysis = kwargs.get("log_analysis") or {}
        combined = " ".join([
            str(report.get("title") or ""),
            str(report.get("description") or ""),
            str(report.get("error_logs") or ""),
            str(report.get("stack_trace") or ""),
        ]).lower()

        relevant = [item for item in related_bugs if float(item.get("similarity_score", 0) or 0) >= 0.35]
        exception = log_analysis.get("exception_type")
        error_message = log_analysis.get("error_message")
        hypotheses = []

        rules = [
            ("null", "Missing null/invalid-object guard or stale object reference", "Null or pointer-style failure evidence"),
            ("timeout", "Timeout, retry, or deadline handling is insufficient", "Timeout/retry symptoms"),
            ("pool exhausted", "Connection/resource pool lifecycle is exhausted or not released", "Resource exhaustion symptoms"),
            ("memory", "State cleanup or memory retention is retaining an invalid resource", "Memory or state-retention symptoms"),
            ("authentication", "Session or authentication state validation is incorrect", "Authentication failure evidence"),
            ("race", "Concurrent state changes may expose an ordering or synchronization defect", "Concurrency or race-condition evidence"),
        ]
        for marker, hypothesis, evidence in rules:
            if marker in combined:
                hypotheses.append({
                    "hypothesis": hypothesis,
                    "explanation": f"{evidence} appears in the submitted report.",
                    "confidence_score": round(min(0.85, 0.48 + 0.08 * len(relevant)), 2),
                })

        for item in relevant[:3]:
            resolution = str(item.get("resolution") or "").strip()
            if resolution and resolution.lower() != "no resolution provided":
                hypotheses.append({
                    "hypothesis": f"Historical pattern associated with bug {item.get('bug_id')}: {resolution}",
                    "explanation": "This candidate is supported by semantic similarity to a historical defect.",
                    "confidence_score": round(min(0.82, float(item.get("similarity_score", 0) or 0)), 2),
                })

        unique = []
        seen = set()
        for item in hypotheses:
            key = item["hypothesis"].lower()
            if key not in seen:
                seen.add(key)
                unique.append(item)

        supporting_evidence = [{
            "bug_id": item.get("bug_id"),
            "title": item.get("title"),
            "description": item.get("description"),
            "resolution": item.get("resolution"),
            "similarity_score": item.get("similarity_score"),
        } for item in relevant[:5]]
        historical_ids = [str(item.get("bug_id")) for item in relevant[:5] if item.get("bug_id")]
        confidence = max((float(item["confidence_score"]) for item in unique), default=0.0)
        status = "completed" if unique and relevant else ("insufficient_evidence" if not unique and not relevant else "partial")
        if not unique:
            status = "insufficient_evidence"

        return {
            "agent": self.name,
            "status": status,
            "root_cause_hypotheses": unique,
            "confidence_score": round(confidence, 2),
            "explanation": "Probable causes are distinguished from retrieval evidence and are not confirmed diagnoses.",
            "supporting_evidence": supporting_evidence,
            "historical_bug_ids": historical_ids,
            "reasoning": {
                "retrieved_historical_evidence": supporting_evidence,
                "agent_generated_reasoning": [
                    f"Exception: {exception}" if exception else "No exception type detected",
                    f"Error: {error_message}" if error_message else "No error message extracted",
                    f"Affected component: {triage.get('affected_component') or report.get('component') or 'General'}",
                ],
                "inferred_hypotheses": unique,
            },
        }
