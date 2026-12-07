from __future__ import annotations

from typing import Any, Dict, List

from app.agents.base_agent import BaseAgent


class DuplicateDetectionAgent(BaseAgent):
    name = "duplicate-detection-agent"

    def analyze(self, report: Dict[str, Any], historical_results: List[Dict[str, Any]] | None = None, **kwargs: Any) -> Dict[str, Any]:
        results = historical_results or []
        likely_threshold = float(kwargs.get("likely_duplicate_threshold", 0.75))
        related_threshold = float(kwargs.get("related_issue_threshold", 0.55))
        matches = []
        for result in results:
            score = float(result.get("similarity_score", 0.0) or 0.0)
            if score < related_threshold:
                continue
            metadata = result.get("metadata") or {}
            matches.append({
                "bug_id": result.get("bug_id"),
                "title": result.get("title"),
                "description": result.get("description"),
                "affected_component": metadata.get("component") or metadata.get("product") or report.get("component"),
                "error_message": metadata.get("error_message"),
                "exception_type": metadata.get("exception_type"),
                "historical_resolution": result.get("resolution"),
                "similarity_score": round(score, 4),
                "explanation": f"Semantic similarity score {score:.2f} met the configured related threshold.",
            })

        top_score = max((item["similarity_score"] for item in matches), default=0.0)
        if top_score >= likely_threshold:
            status = "completed"
            duplicate_status = "Likely Duplicate"
            is_duplicate = True
            explanation = f"The strongest match scored {top_score:.2f}, above the likely-duplicate threshold of {likely_threshold:.2f}."
        elif top_score >= related_threshold:
            status = "completed"
            duplicate_status = "Related Issue"
            is_duplicate = False
            explanation = f"The strongest match scored {top_score:.2f}; it is related but does not meet the duplicate threshold."
        else:
            status = "completed"
            duplicate_status = "New / No Significant Match"
            is_duplicate = False
            explanation = "No retrieved bug met the configured related-issue or duplicate thresholds."

        return {
            "agent": self.name,
            "status": status,
            "duplicate_status": duplicate_status,
            "is_duplicate": is_duplicate,
            "matching_bugs": matches,
            "bug_id": report.get("bug_id"),
            "similarity_score": top_score,
            "historical_resolution": matches[0]["historical_resolution"] if matches else None,
            "explanation": explanation,
            "confidence_score": round(top_score, 2),
        }
