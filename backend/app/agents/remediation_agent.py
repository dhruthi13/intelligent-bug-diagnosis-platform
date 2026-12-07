from __future__ import annotations

from typing import Any, Dict, List

from app.agents.base_agent import BaseAgent


class RemediationAgent(BaseAgent):
    name = "remediation-agent"

    def analyze(self, report: Dict[str, Any], historical_results: List[Dict[str, Any]] | None = None, **kwargs: Any) -> Dict[str, Any]:
        historical_results = historical_results or []
        root_cause = kwargs.get("root_cause") or {}
        log_analysis = kwargs.get("log_analysis") or {}
        duplicate = kwargs.get("duplicate") or {}
        recommendations = []

        resolved_items = [
            item for item in historical_results
            if str(item.get("resolution") or "").strip()
            and str(item.get("resolution")).lower() not in {"no resolution provided", "no resolution recorded"}
        ]
        for item in resolved_items[:3]:
            recommendations.append({
                "recommendation_description": f"Review the historical resolution for {item.get('bug_id')}: {item.get('resolution')}",
                "implementation_guidance": "Adapt the resolved approach to the current component and tests; do not assume the historical change is directly applicable.",
                "supporting_historical_bugs": [item.get("bug_id")],
                "evidence_type": "historical_evidence",
                "confidence_score": round(float(item.get("similarity_score", 0) or 0), 2),
                "validation_steps": ["Reproduce the bug", "Apply the change locally", "Run targeted unit/integration tests", "Verify the original symptom is resolved"],
                "explanation": "This recommendation is tied to a retrieved historical resolution.",
            })

        exception = log_analysis.get("exception_type")
        if exception:
            recommendations.append({
                "recommendation_description": f"Add explicit handling and validation for {exception} at the failing boundary.",
                "implementation_guidance": "Inspect the extracted failure point, validate inputs/state, return or log an actionable error, and avoid swallowing the exception.",
                "supporting_historical_bugs": root_cause.get("historical_bug_ids", [])[:3],
                "evidence_type": "agent_generated_reasoning",
                "confidence_score": round(float(log_analysis.get("confidence_score", 0) or 0), 2),
                "validation_steps": ["Add a focused regression test", "Exercise the exception path", "Confirm caller and logging behavior"],
                "explanation": "The log analysis identified a specific exception and failure context.",
            })

        if not recommendations:
            recommendations.append({
                "recommendation_description": "Investigate the component and collect a reproducible test case plus technical logs.",
                "implementation_guidance": "Trace the submitted symptom through the affected component and identify the smallest failing unit.",
                "supporting_historical_bugs": [],
                "evidence_type": "general_best_practice",
                "confidence_score": 0.25,
                "validation_steps": ["Create a minimal reproduction", "Add diagnostic assertions/logging", "Run existing component tests"],
                "explanation": "The available evidence is insufficient for a bug-specific fix.",
            })

        status = "completed" if resolved_items or exception else "insufficient_evidence"
        if duplicate.get("duplicate_status") == "Likely Duplicate" and resolved_items:
            status = "partial"
        return {
            "agent": self.name,
            "status": status,
            "recommendations": recommendations,
            "recommendation_description": recommendations[0]["recommendation_description"] if recommendations else None,
            "implementation_guidance": recommendations[0]["implementation_guidance"] if recommendations else None,
            "supporting_historical_bugs": root_cause.get("historical_bug_ids", []),
            "evidence_type": [item["evidence_type"] for item in recommendations],
            "confidence_score": max((float(item["confidence_score"]) for item in recommendations), default=0.0),
            "validation_steps": recommendations[0]["validation_steps"] if recommendations else [],
            "explanation": "Recommendations are evidence-based suggestions, not verified fixes or claims that code was changed.",
        }
