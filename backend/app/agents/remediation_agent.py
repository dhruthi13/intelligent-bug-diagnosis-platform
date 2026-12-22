from __future__ import annotations

from app.agents.evidence import RELATED, technical_matches
from typing import Any, Dict, List

from app.agents.base_agent import BaseAgent


class RemediationAgent(BaseAgent):
    name = "remediation-agent"

    def analyze(self, report: Dict[str, Any], historical_results: List[Dict[str, Any]] | None = None, **kwargs: Any) -> Dict[str, Any]:
        historical_results = historical_results or []
        triage = kwargs.get("triage") or {}
        root_cause = kwargs.get("root_cause") or {}
        log_analysis = kwargs.get("log_analysis") or {}
        duplicate = kwargs.get("duplicate") or {}
        recommendations = []

        scoped = dict(report, component=triage.get("affected_component") or report.get("component"))
        resolved_items = [
            item for item in technical_matches(scoped, historical_results, log_analysis, RELATED, diagnosis=True)
            if str(item.get("resolution") or "").strip()
            and ("historical_bug_ids" not in root_cause or item["bug_id"] in root_cause["historical_bug_ids"])
            and len(str(item["resolution"]).split()) >= 3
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
        failure_point = log_analysis.get("failure_point") or {}
        location = " · ".join(
            part for part in [
                failure_point.get("file_name"),
                failure_point.get("method_name"),
                f"line {failure_point['line_number']}" if failure_point.get("line_number") else None,
            ] if part
        )
        component = triage.get("affected_component") or report.get("component") or "the affected component"

        if exception:
            recommendations.append({
                "recommendation_description": f"Add explicit handling and validation for {exception} at the failing boundary in {component}.",
                "implementation_guidance": (
                    f"Inspect {location}, validate inputs/state, return or log an actionable error, and avoid swallowing the exception."
                    if location
                    else "Inspect the extracted failure point, validate inputs/state, return or log an actionable error, and avoid swallowing the exception."
                ),
                "supporting_historical_bugs": root_cause.get("historical_bug_ids", [])[:3],
                "evidence_type": "agent_generated_reasoning",
                "confidence_score": round(float(log_analysis.get("confidence_score", 0) or 0), 2),
                "validation_steps": ["Add a focused regression test", "Exercise the exception path", "Confirm caller and logging behavior"],
                "explanation": "The log analysis identified a specific exception and failure context.",
            })

        hypotheses = root_cause.get("root_cause_hypotheses") or []
        inferred_hypotheses = [
            item for item in hypotheses
            if not str(item.get("hypothesis") or "").startswith("Historical pattern associated with bug")
        ]
        if inferred_hypotheses:
            top_hypothesis = inferred_hypotheses[0]
            recommendations.append({
                "recommendation_description": f"Address suspected root cause in {component}: {top_hypothesis['hypothesis']}",
                "implementation_guidance": (
                    f"Verify this hypothesis around {location or component}, add defensive boundary checks or cleanup logic, and confirm under load/edge cases."
                ),
                "supporting_historical_bugs": root_cause.get("historical_bug_ids", [])[:3],
                "evidence_type": "agent_generated_reasoning",
                "confidence_score": round(min(0.80, float(top_hypothesis.get("confidence_score", 0.45) or 0.45)), 2),
                "validation_steps": ["Verify the hypothesized failure trigger", "Implement a targeted fix", "Run regression and integration tests"],
                "explanation": "Generated from Root Cause Analysis hypotheses and Triage context (not a confirmed fix).",
            })

        if inferred_hypotheses:
            cause = top_hypothesis["hypothesis"].lower()
            actions = [
                ("truthiness fallback", "Select the default only when the callback is None. Preserve and invoke falsey callables.",
                 "Test an omitted callback, a falsey callable that rejects input and a normal callable."),
                ("missing-key read", "Use a non-mutating get for lookup. Register keys only when real items arrive.",
                 "Check that membership and direct misses leave the key set unchanged and present keys remain visible."),
                ("size validation", "Validate size before consuming the iterator. For an empty-result contract return immediately at zero and reject negative sizes.",
                 "Verify zero and negative sizes leave the iterator untouched and positive sizes preserve all items."),
                ("denominator", "Validate the denominator before division. Handle zero at the API boundary without an unhandled exception.",
                 "Check zero, positive, negative and missing divisors and verify response status and body."),
                ("pool", "Release borrowed connections in finally or a scoped resource block. Bound retries and pool waits.",
                 "Repeat requests under load and verify that active connections return to baseline after errors."),
                ("null", "Check for a missing object before property access and handle the absent profile explicitly.",
                 "Test absent, partially loaded and complete objects."),
                ("session expiry is detected", "Map the session expiry exception to the specified authentication response at the HTTP boundary. Keep token checks in place.",
                 "Verify expiry returns the documented client error, malformed tokens are rejected and a valid session succeeds."),
                ("session", "Validate token expiry before accessing session state. Reject expired sessions and require reauthentication.",
                 "Verify expired and malformed tokens fail and a fresh session succeeds."),
                ("dictionary", "Check for the required key before lookup. Distinguish missing entries from valid zero values.",
                 "Test missing keys, present values, zero and empty input."),
                ("bounds", "Check sequence bounds before indexing, including the empty sequence.",
                 "Test the first and last valid indices and both out-of-range boundaries."),
            ]
            for marker, action, check in actions:
                if marker not in cause:
                    continue
                contract = str(report.get("expected_behavior") or "").strip()
                guidance = f"At {location or component}, {action[0].lower() + action[1:]}"
                if contract:
                    guidance += f" Preserve the reported contract: {contract}"
                recommendations = [rec for rec in recommendations if rec["evidence_type"] == "historical_evidence"]
                if marker == "denominator":
                    resolved_items = [item for item in resolved_items if any(
                        term in item["resolution"].lower() for term in ("divis", "divid", "zero", "denominator"))]
                    recommendations = [rec for rec in recommendations if any(
                        term in rec["recommendation_description"].lower() for term in ("divis", "divid", "zero", "denominator"))]
                recommendations.insert(0, {
                    "recommendation_description": action, "implementation_guidance": guidance,
                    "supporting_historical_bugs": [], "evidence_type": "agent_generated_reasoning",
                    "confidence_score": top_hypothesis["confidence_score"],
                    "validation_steps": [check, "Verify the original successful behavior is unchanged."],
                    "explanation": "Proposed from the leading hypothesis. Confirm with a regression test.",
                })
                break

        if duplicate.get("duplicate_status") == "Likely Duplicate" and duplicate.get("matching_bugs"):
            top_dup = duplicate["matching_bugs"][0]
            recommendations.append({
                "recommendation_description": f"Cross-check against likely duplicate {top_dup.get('bug_id')} ({top_dup.get('title')}) before implementing a separate patch.",
                "implementation_guidance": "Compare reproduction steps and stack trace against the matched report to avoid duplicating work.",
                "supporting_historical_bugs": [top_dup.get("bug_id")] if top_dup.get("bug_id") else [],
                "evidence_type": "historical_evidence" if top_dup.get("historical_resolution") else "agent_generated_reasoning",
                "confidence_score": round(float(duplicate.get("similarity_score", 0) or 0), 2),
                "validation_steps": ["Compare symptoms and component", "Confirm whether the prior resolution applies"],
                "explanation": "Duplicate Detection identified a strong semantic match.",
            })

        if not recommendations:
            recommendations.append({
                "recommendation_description": "Investigate the component and collect a reproducible test case plus technical logs.",
                "implementation_guidance": "Trace the submitted symptom through the affected component and identify the smallest failing unit.",
                "supporting_historical_bugs": [],
                "evidence_type": "general_best_practice",
                "confidence_score": 0.0,
                "validation_steps": ["Create a minimal reproduction", "Add diagnostic assertions/logging", "Run existing component tests"],
                "explanation": "The available evidence is insufficient for a bug-specific fix.",
            })

        has_evidence = bool(resolved_items or exception or inferred_hypotheses)
        status = "completed" if has_evidence else "insufficient_evidence"
        if duplicate.get("duplicate_status") == "Likely Duplicate" and resolved_items:
            status = "partial"
        elif not resolved_items and (exception or inferred_hypotheses):
            status = "partial"

        explanation = (
            "Insufficient historical or diagnostic evidence is available for a bug-specific remediation; only general troubleshooting steps are provided."
            if status == "insufficient_evidence"
            else "Recommendations are evidence-based suggestions distinguishing historical resolutions from agent reasoning, not verified fixes."
        )
        return {
            "agent": self.name,
            "status": status,
            "recommendations": recommendations,
            "recommendation_description": recommendations[0]["recommendation_description"] if recommendations else None,
            "implementation_guidance": recommendations[0]["implementation_guidance"] if recommendations else None,
            "supporting_historical_bugs": [item["bug_id"] for item in resolved_items[:3]],
            "evidence_type": [item["evidence_type"] for item in recommendations],
            "confidence_score": max((float(item["confidence_score"]) for item in recommendations), default=0.0),
            "validation_steps": recommendations[0]["validation_steps"] if recommendations else [],
            "explanation": explanation,
        }
