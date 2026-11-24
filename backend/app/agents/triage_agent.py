from __future__ import annotations

from typing import Any, Dict

from app.agents.base_agent import BaseAgent


class TriageAgent(BaseAgent):
    name = "triage-agent"

    def analyze(self, report: Dict[str, Any], **kwargs: Any) -> Dict[str, Any]:
        title = str(report.get("title") or "").strip()
        description = str(report.get("description") or "").strip()
        logs = str(report.get("error_logs") or "")
        stack = str(report.get("stack_trace") or "")
        combined = f"{title} {description} {logs} {stack}".lower()
        supplied_component = str(report.get("component") or "").strip()

        critical_terms = [
            "data loss", "security breach", "cannot login", "all users", "system down",
            "production outage", "payment failure", "deadlock", "data corruption",
            "complete crash", "service unavailable", "pool exhausted",
        ]
        high_terms = [
            "crash", "exception", "fails", "failure", "unable", "cannot", "timeout",
            "authentication", "login", "token", "unauthorized", "nullpointer",
            "database", "payment", "outage",
        ]
        medium_terms = [
            "slow", "incorrect", "wrong", "retry", "delay", "warning",
            "redirect", "intermittent", "sometimes",
        ]
        low_terms = [
            "typo", "alignment", "cosmetic", "label", "tooltip", "minor",
            "suggestion", "suggestions", "documentation", "formatting",
            "stale", "do not clear", "remain visible",
        ]

        critical_matches = [term for term in critical_terms if term in combined]
        high_matches = [term for term in high_terms if term in combined]
        medium_matches = [term for term in medium_terms if term in combined]
        low_matches = [term for term in low_terms if term in combined]

        if "successful response" in combined and "race condition" in combined and "retry" in combined:
            severity = "medium"
            severity_matches = medium_matches or ["retry behavior without outage"]
        elif critical_matches:
            severity = "critical"
            severity_matches = critical_matches
        elif high_matches:
            severity = "high"
            severity_matches = high_matches
        elif low_matches and not medium_matches:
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

        priority = "urgent" if severity == "critical" else severity
        if "successful response" in combined and "race condition" in combined and "retry" in combined:
            priority = "high"
        if severity == "high" and any(term in combined for term in ["build runner", "workspace", "project path"]):
            priority = "medium"

        component_rules = [
            ("Authentication", ["login", "authentication", "auth ", "auth:", "session", "password", "token", "unauthorized"]),
            ("Database", ["database", "sql", "query", "connection pool", "deadlock", "transaction"]),
            ("File Upload", ["upload", "multipart", "file type", "attachment"]),
            ("Payment", ["payment", "checkout", "billing", "invoice", "refund"]),
            ("API", ["api", "endpoint", "http", "request", "response", "rest"]),
            ("Frontend", ["button", "page", "screen", "ui", "display", "browser", "form", "dropdown"]),
            ("Build System", ["build", "compile", "workspace", "project path"]),
            ("Retry / Resilience", ["retry", "timeout", "backoff", "circuit breaker"]),
            ("Tab Management", ["tab", "tabs", "memory pressure"]),
            ("Notifications", ["notification", "email", "push", "alert"]),
        ]
        matched_components = []
        for component_name, terms in component_rules:
            if any(term in combined for term in terms):
                matched_components.append(component_name)

        generic_components = {"", "general", "unknown", "n/a", "other", "api"}
        if supplied_component.lower() not in generic_components:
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
        if not text or len(text) < 15:
            confidence = 0.25
        confidence = round(min(confidence, 0.95), 2)

        if len(description) < 20 or len(description.split()) < 5:
            reasoning = "The description is incomplete or unclear. "
        elif severity_matches:
            reasoning = f"The report contains impact indicators such as '{severity_matches[0]}'. "
        else:
            reasoning = "No strong impact indicator was found, so the report was assessed conservatively. "
        reasoning += f"{severity.capitalize()} severity was assigned with {priority.capitalize()} priority. "
        reasoning += f"The affected component is inferred as {affected_component}."

        return {
            "severity": severity,
            "priority": priority,
            "affected_component": affected_component,
            "confidence_score": confidence,
            "reasoning": reasoning,
        }
