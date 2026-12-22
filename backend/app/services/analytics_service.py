import json
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from typing import Any, Dict, Iterable, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.bug import BugReport


def parse_json(value: Any, default: Any) -> Any:
    if not value:
        return default
    try:
        return json.loads(value)
    except (TypeError, json.JSONDecodeError):
        return default


def exception_category(exception: str) -> str:
    name = exception.rsplit(".", 1)[-1].lower()
    if not name:
        return "Unclassified"
    if name in {"syntaxerror", "indentationerror", "taberror"}:
        return "Syntax error"
    if name in {"keyerror", "indexerror", "valueerror", "typeerror", "validationerror"}:
        return "Data error"
    if "timeout" in name or name == "memoryerror":
        return "Performance"
    if name == "assertionerror":
        return "Assertion failure"
    return "Other exception"


class DefectAnalyticsService:
    def calculate(
        self,
        db: Session,
        component: Optional[str] = None,
        severity: Optional[str] = None,
        priority: Optional[str] = None,
        exception_type: Optional[str] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
        rag_service: Any = None,
        owner_id: Optional[int] = None,
        language: Optional[str] = None,
    ) -> Dict[str, Any]:
        query = db.query(BugReport)
        if owner_id is not None:
            query = query.filter(BugReport.owner_id == owner_id)
        language_column = func.lower(func.trim(BugReport.language))
        languages = {}
        for (value,) in query.with_entities(BugReport.language).distinct():
            if value and value.strip():
                languages.setdefault(value.strip().lower(), value.strip())
        if language:
            query = query.filter(language_column == language.strip().lower())
        invalid_filter = None
        parsed_from = None
        parsed_to = None
        if date_from:
            try:
                parsed_from = datetime.fromisoformat(date_from)
            except ValueError:
                invalid_filter = "date_from must be an ISO-8601 date or datetime."
        if date_to:
            try:
                parsed_to = datetime.fromisoformat(date_to)
                if len(date_to.strip()) == 10:
                    parsed_to = parsed_to + timedelta(days=1) - timedelta(microseconds=1)
            except ValueError:
                invalid_filter = invalid_filter or "date_to must be an ISO-8601 date or datetime."
        if parsed_from and parsed_to and parsed_from > parsed_to:
            invalid_filter = "date_from cannot be later than date_to."
        if invalid_filter:
            return {
                "total_bugs": 0,
                "severity": {},
                "priority": {},
                "components": {},
                "exceptions": {},
                "error_patterns": {},
                "root_cause_hypotheses": {},
                "duplicate_statuses": {},
                "duplicate_clusters": [],
                "remediation_patterns": {},
                "trend": [],
                "historical_summary": None,
                "filters": {
                    "component": component, "language": language,
                    "severity": severity,
                    "priority": priority,
                    "exception_type": exception_type,
                    "date_from": date_from,
                    "date_to": date_to,
                },
                "insufficient_data": True,
                "invalid_filter": invalid_filter,
            }
        if component:
            query = query.filter(BugReport.component.ilike(f"%{component}%"))
        if severity:
            query = query.filter(BugReport.severity.ilike(f"%{severity}%"))
        if priority:
            query = query.filter(BugReport.priority.ilike(f"%{priority}%"))
        if parsed_from:
            query = query.filter(BugReport.created_at >= parsed_from)
        if parsed_to:
            query = query.filter(BugReport.created_at <= parsed_to)

        bugs = query.order_by(BugReport.created_at.asc()).all()
        severity_counts = Counter()
        priority_counts = Counter()
        component_counts = Counter()
        exception_counts = Counter()
        categories = Counter()
        reproduction = Counter()
        error_patterns = Counter()
        root_causes = Counter()
        duplicate_counts = Counter()
        resolutions = Counter()
        remediation_counts = Counter()
        cluster_map: Dict[str, Dict[str, Any]] = {}
        trend = defaultdict(int)

        filtered_bugs = []
        for bug in bugs:
            log = parse_json(bug.log_analysis, {})
            root = parse_json(bug.root_cause_analysis, {})
            duplicate = parse_json(bug.duplicate_detection, {})
            remediation = parse_json(bug.remediation, {})

            exception = str(log.get("exception_type") or "").strip()
            error_message = str(log.get("error_message") or "").strip()
            if exception_type and exception.lower() != exception_type.lower():
                continue

            categories[exception_category(exception)] += 1
            steps = " ".join((bug.steps_to_reproduce or "").split())
            if steps:
                reproduction[steps] += 1
            if exception:
                exception_counts[exception] += 1
            if error_message:
                normalized_error = " ".join(error_message.lower().split())
                error_patterns[normalized_error] += 1

            for hypothesis in root.get("root_cause_hypotheses") or []:
                value = str(hypothesis.get("hypothesis") or "").strip()
                if value:
                    root_causes[value] += 1

            duplicate_status = str(duplicate.get("duplicate_status") or "New / No Significant Match")
            duplicate_counts[duplicate_status] += 1

            matching_bugs = duplicate.get("matching_bugs") or []
            if matching_bugs:
                anchor = matching_bugs[0]
                anchor_id = str(anchor.get("bug_id") or "").strip()
                if anchor_id and anchor_id != bug.bug_id and float(anchor.get("similarity_score") or 0) > 0:
                    cluster = cluster_map.setdefault(anchor_id, {
                        "anchor_bug_id": anchor_id,
                        "anchor_title": str(anchor.get("title") or anchor_id),
                        "related_bug_ids": [],
                        "match_count": 0,
                        "top_similarity": 0.0,
                    })
                    if bug.bug_id not in cluster["related_bug_ids"]:
                        cluster["related_bug_ids"].append(bug.bug_id)
                        cluster["match_count"] += 1
                    cluster["top_similarity"] = max(
                        cluster["top_similarity"],
                        float(anchor.get("similarity_score") or 0.0),
                    )

            recommendations = remediation.get("recommendations") or []
            for recommendation in recommendations:
                value = str(recommendation.get("recommendation_description") or "").strip()
                if value:
                    remediation_counts[value] += 1

            if bug.confirmed_resolution and bug.resolution_status in {"resolved", "closed"}:
                resolutions[bug.confirmed_resolution] += 1
            filtered_bugs.append(bug)
            severity_counts[(bug.severity or "unknown").lower()] += 1
            priority_counts[(bug.priority or "unknown").lower()] += 1
            component_counts[bug.component or "unknown"] += 1
            day = bug.created_at.date().isoformat() if bug.created_at else "unknown"
            trend[day] += 1

        duplicate_clusters = sorted(
            cluster_map.values(),
            key=lambda item: (-item["match_count"], -item["top_similarity"]),
        )[:10]

        historical_summary = None
        if rag_service is not None:
            try:
                historical_summary = rag_service.historical_stats()
            except Exception:
                historical_summary = None

        return {
            "total_bugs": len(filtered_bugs),
            "languages": sorted(languages.values(), key=str.lower),
            "categories": dict(categories.most_common()),
            "confirmed_resolutions": dict(resolutions.most_common(20)),
            "unique_patterns": len(error_patterns),
            "reproduction_patterns": dict(reproduction.most_common(20)),
            "severity": dict(sorted(severity_counts.items())),
            "priority": dict(sorted(priority_counts.items())),
            "components": dict(sorted(component_counts.items(), key=lambda item: (-item[1], item[0]))),
            "exceptions": dict(exception_counts.most_common(20)),
            "error_patterns": dict(error_patterns.most_common(20)),
            "root_cause_hypotheses": dict(root_causes.most_common(20)),
            "duplicate_statuses": dict(duplicate_counts),
            "duplicate_clusters": duplicate_clusters,
            "remediation_patterns": dict(remediation_counts.most_common(20)),
            "trend": [{"date": key, "count": value} for key, value in sorted(trend.items())],
            "historical_summary": historical_summary,
            "filters": {
                "component": component, "language": language,
                "severity": severity,
                "priority": priority,
                "exception_type": exception_type,
                "date_from": date_from,
                "date_to": date_to,
            },
            "insufficient_data": len(filtered_bugs) == 0,
        }
