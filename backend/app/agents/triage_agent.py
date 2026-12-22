from __future__ import annotations

import re
from typing import Any, Dict

from app.agents.base_agent import BaseAgent


class TriageAgent(BaseAgent):
    name = "triage-agent"

    def analyze(self, report: Dict[str, Any], **kwargs: Any) -> Dict[str, Any]:
        title = str(report.get("title") or "").strip()
        description = str(report.get("description") or "").strip()
        expected_behavior = str(report.get("expected_behavior") or "").strip()
        actual_behavior = str(report.get("actual_behavior") or "").strip()
        environment = str(report.get("environment") or "").strip()
        logs = str(report.get("error_logs") or "")
        stack = str(report.get("stack_trace") or "")
        combined = f"{title} {description} {actual_behavior} {expected_behavior} {environment} {logs} {stack}".lower()
        supplied_component = str(report.get("component") or "").strip()

        critical_terms = [
            "data loss", "security breach", "cannot login", "all users", "system down",
            "production outage", "payment failure", "deadlock", "data corruption",
            "complete crash", "service unavailable", "pool exhausted", "pool exhaustion",
        ]
        high_terms = [
            "crash", "exception", "fails", "failure", "unable", "cannot", "timeout",
            "authentication", "login", "token", "unauthorized", "nullpointer", "nullreference",
            "database", "payment", "outage", "memoryerror", "segfault",
        ]
        medium_terms = [
            "slow", "incorrect", "wrong", "retry", "retries", "delay", "warning",
            "redirect", "intermittent", "sometimes", "race condition", "degraded",
        ]
        low_terms = [
            "typo", "alignment", "spacing", "padding", "cosmetic", "label", "tooltip", "minor",
            "suggestion", "suggestions", "documentation", "formatting",
            "stale", "do not clear", "remain visible",
        ]

        critical_matches = [term for term in critical_terms if term in combined]
        high_matches = [term for term in high_terms if term in combined]
        crash = re.search(r"\b(sigsegv|sigabrt|segmentation fault|core dumped)\b", combined)
        if crash:
            high_matches.append(crash.group())
        presentation_only = (
            re.search(r"\b(alignment|spacing|cosmetic|font|padding|typo)\b", combined)
            and not re.search(r"\b(result|calculation|total|price|amount|value|output|data|status|response)s?\b", combined)
        )
        medium_matches = [term for term in medium_terms if re.search(rf"\b{re.escape(term)}\b", combined)]
        low_matches = [term for term in low_terms if term in combined]

        has_mitigating_success = "successful response" in combined or "still succeeds" in combined
        if critical_matches:
            severity = "critical"
            severity_matches = critical_matches
        elif has_mitigating_success and medium_matches and not crash:
            severity = "medium"
            severity_matches = medium_matches
        elif high_matches:
            severity = "high"
            severity_matches = high_matches
        elif low_matches and not (set(medium_matches) - ({"warning", "wrong", "incorrect"} if presentation_only else {"warning"})):
            severity = "low"
            severity_matches = low_matches
        elif medium_matches:
            severity = "medium"
            severity_matches = medium_matches
        else:
            severity = str(report.get("severity") or "medium").lower()
            if severity not in {"critical", "high", "medium", "low"}:
                severity = "medium"
            severity_matches = []

        # Separate Priority (operational urgency) from Severity (technical impact).
        priority_scale = ["low", "medium", "high", "urgent"]
        baseline_index = {"low": 0, "medium": 1, "high": 2, "critical": 3}[severity]

        urgency_boost_terms = [
            "all users", "production", "outage", "security", "data loss", "deadlock",
            "payment", "cannot login", "blocker", "immediate", "duplicate requests",
            "race condition", "stale data",
        ]
        urgency_reduce_terms = [
            "workaround", "non-ascii", "locale-specific", "dev only", "local only",
            "build runner", "workspace", "project path", "documentation",
        ]
        urgency_boosts = [term for term in urgency_boost_terms if term in combined]
        urgency_reductions = [term for term in urgency_reduce_terms if term in combined]

        priority_index = baseline_index
        if urgency_boosts and not urgency_reductions:
            priority_index = min(3, priority_index + 1)
        elif urgency_reductions and not urgency_boosts and priority_index > 0:
            priority_index = max(0, priority_index - 1)

        if severity == "critical":
            priority = "urgent"
        elif severity == "low" and "stale data" in combined:
            priority = "medium"
        else:
            priority = priority_scale[priority_index]

        component_rules = [
            ("Authentication", ["login", "authentication", "auth ", "auth:", "session", "password", "token", "unauthorized"]),
            ("Database", ["database", "sql", "query", "connection pool", "deadlock", "transaction", "sqlite", "postgres", "mysql"]),
            ("File Upload", ["upload", "multipart", "file type", "attachment"]),
            ("Payment", ["payment", "checkout", "billing", "invoice", "refund"]),
            ("API", ["api", "endpoint", "http", "request", "response", "rest"]),
            ("Frontend", ["button", "page", "screen", "ui", "display", "browser", "form", "dropdown"]),
            ("Build System", ["build", "compile", "workspace", "project path"]),
            ("Retry / Resilience", ["retry", "retries", "timeout", "backoff", "circuit breaker"]),
            ("Tab Management", ["tab", "tabs", "memory pressure"]),
            ("Notifications", ["notification", "email", "push", "alert"]),
        ]
        matched_components = []
        for component_name, terms in component_rules:
            if any(re.search(r"\b" + re.escape(term.strip()) + r"\b", combined) for term in terms):
                matched_components.append(component_name)

        generic_components = {"", "general", "unknown", "n/a", "other", "api"}
        api_failure = re.search(r"\b(api|endpoint|http|route)\b", (title+" "+description).lower()) and (
            "zerodivision" in combined or "division by zero" in combined)
        if api_failure:
            affected_component = "API"
            component_matches = 1
        elif supplied_component.lower() not in generic_components:
            affected_component = supplied_component
            component_matches = 1
        elif matched_components:
            affected_component = matched_components[0]
            component_matches = len(matched_components)
        else:
            affected_component = "General"
            component_matches = 0

        text = f"{title} {description}".strip()
        evidence_points = len(severity_matches) + component_matches
        completeness = 0
        if len(title) >= 3:
            completeness += 1
        if len(description) >= 10:
            completeness += 1
        if logs or stack:
            completeness += 1
        if supplied_component and supplied_component.lower() not in generic_components:
            completeness += 1

        confidence = 0.30 + 0.10 * min(evidence_points, 4) + 0.08 * completeness
        if not text or len(text) < 15 or len(description.split()) < 5:
            confidence = min(confidence, 0.35)
        confidence = round(min(confidence, 0.95), 2)

        if len(description) < 20 or len(description.split()) < 5:
            reasoning = "The description is incomplete or unclear. "
        elif severity_matches:
            reasoning = f"The report contains impact indicators such as '{severity_matches[0]}'. "
        else:
            reasoning = "No strong impact indicator was found, so the report was assessed conservatively. "
        reasoning += f"{severity.capitalize()} severity was assigned based on technical impact, and {priority.capitalize()} priority based on operational urgency"
        if urgency_boosts:
            reasoning += f" (urgency factor: {urgency_boosts[0]})"
        elif urgency_reductions:
            reasoning += f" (localized scope factor: {urgency_reductions[0]})"
        reasoning += f". The affected component is inferred as {affected_component}."

        return {
            "reported_component": supplied_component,
            "reported_severity": report.get("severity"),
            "reported_priority": report.get("priority"),
            "severity": severity,
            "priority": priority,
            "affected_component": affected_component,
            "confidence_score": confidence,
            "reasoning": reasoning,
        }
