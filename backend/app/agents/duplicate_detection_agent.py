from __future__ import annotations

from typing import Any, Dict, List

from app.agents.base_agent import BaseAgent


class DuplicateDetectionAgent(BaseAgent):
    name = "duplicate-detection-agent"

    def analyze(self, report: Dict[str, Any], historical_results: List[Dict[str, Any]] | None = None, **kwargs: Any) -> Dict[str, Any]:
        historical_results = historical_results or []
        if not historical_results:
            return {
                "agent": self.name,
                "duplicate_candidates": [],
                "is_likely_duplicate": False,
                "summary": "No historical matches were available for duplicate assessment.",
            }

        candidates = []
        for result in historical_results:
            score = float(result.get("similarity_score", 0.0))
            if score >= 0.6:
                candidates.append({
                    "bug_id": result.get("bug_id"),
                    "title": result.get("title"),
                    "score": score,
                })

        return {
            "agent": self.name,
            "duplicate_candidates": candidates,
            "is_likely_duplicate": bool(candidates),
            "summary": "Compared the current bug to similar historical defects using semantic similarity.",
        }
