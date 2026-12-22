from __future__ import annotations

import re

from app.agents.evidence import RELATED, LIKELY, technical_matches
from typing import Any, Dict, List

from app.agents.base_agent import BaseAgent


def title_terms(title):
    text = re.sub(r"([a-z])([A-Z])", r"\1 \2", str(title or "")).lower()
    text = re.sub(r"\bnpe\b|null ?pointer(?:exception)?", "null pointer", text)
    text = re.sub(r"\bwhite\s*space\b", "space", text)
    stop = set("a an is in of on for when to the from and with bug fails error issue wrong unexpected at after before request response server client page load loading user api report database".split())
    return {word.removesuffix("ing").removesuffix("ed") if len(word) > 6 else word
            for word in re.findall(r"[a-z]{3,}", text) if word not in stop}


def corroborated(left, right):
    a, b = title_terms(left), title_terms(right)
    common = a & b
    if any({x, y} <= (a | b) and not ({x, y} <= common)
           for x, y in [("start", "stop"), ("enable", "disable"), ("import", "export"), ("read", "write")]):
        return False
    return len(common) >= 4 and len(common) >= .6 * min(len(a), len(b))


class DuplicateDetectionAgent(BaseAgent):
    name = "duplicate-detection-agent"

    def analyze(self, report: Dict[str, Any], historical_results: List[Dict[str, Any]] | None = None, **kwargs: Any) -> Dict[str, Any]:
        results = historical_results or []
        likely_threshold = float(kwargs.get("likely_duplicate_threshold", LIKELY))
        related_threshold = float(kwargs.get("related_issue_threshold", RELATED))
        matches = []
        for result in technical_matches(report, results, kwargs.get("log_analysis"), related_threshold):
            score = float(result.get("similarity_score", 0.0) or 0.0)
            if score < related_threshold:
                continue
            metadata = result.get("metadata") or {}
            matches.append({
                "bug_id": result.get("bug_id"),
                "title": result.get("title"),
                "description": result.get("description"),
                "affected_component": metadata.get("component") or metadata.get("product") or report.get("component"),
                "source": metadata.get("source") or "historical",
                "error_message": metadata.get("error_message"),
                "exception_type": metadata.get("exception_type"),
                "historical_resolution": result.get("resolution"),
                "historical_root_cause": metadata.get("confirmed_root_cause"),
                "similarity_score": round(score, 4),
                "explanation": f"Semantic similarity score {score:.2f} met the configured related threshold.",
            })

        matches.sort(key=lambda item: item["similarity_score"], reverse=True)
        top_score = matches[0]["similarity_score"] if matches else 0.0
        primary = matches[0] if matches else {}
        previous_component = str(primary.get("affected_component") or "").casefold()
        component = str((kwargs.get("triage") or {}).get("affected_component") or report.get("component") or "").casefold()
        mismatch = (previous_component not in {"", "unknown", "general"} and component not in {"", "unknown", "general"}
                    and previous_component != component)
        runner_up = matches[1]["similarity_score"] if len(matches) > 1 else 0
        strong_title = (
            "likely_duplicate_threshold" not in kwargs
            and top_score >= max(related_threshold, .65)
            and top_score - runner_up >= .12
            and corroborated(report.get("title"), primary.get("title"))
        )
        if (top_score >= likely_threshold or strong_title) and not mismatch:
            status = "completed"
            duplicate_status = "Likely Duplicate"
            is_duplicate = True
            explanation = f"The strongest match scored {top_score:.2f}, above the likely-duplicate threshold of {likely_threshold:.2f}."
            if top_score < likely_threshold:
                explanation = f"Similarity {top_score:.2f} corroborated by distinctive shared title terms and a clear lead over other eligible matches."
        elif top_score >= related_threshold:
            status = "completed"
            duplicate_status = "Related Issue"
            is_duplicate = False
            explanation = f"The strongest match scored {top_score:.2f}; the score or component match is insufficient for a likely duplicate."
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
