from __future__ import annotations

from typing import Any, Dict, List

from app.agents.base_agent import BaseAgent


class RemediationAgent(BaseAgent):
    name = "remediation-agent"

    def analyze(self, report: Dict[str, Any], historical_results: List[Dict[str, Any]] | None = None, **kwargs: Any) -> Dict[str, Any]:
        recommendations = [
            "Review the code path associated with the reported error and add explicit guards around failure conditions.",
            "Check whether cleanup logic is triggered on all exit paths before returning shared state.",
        ]

        if historical_results:
            resolved = [
                result.get("resolution") or "Revisit prior fixes for analogous defects."
                for result in historical_results[:2]
            ]
            recommendations.extend(resolved)

        return {
            "agent": self.name,
            "recommendations": recommendations[:5],
            "summary": "Suggested remediation is grounded in similar historical fixes and common defect patterns.",
        }
