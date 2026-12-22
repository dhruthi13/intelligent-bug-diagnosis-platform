from __future__ import annotations

import re
import ast
from app.agents.evidence import RELATED, technical_matches, signals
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

        scoped = dict(report, component=triage.get("affected_component") or report.get("component"))
        relevant = list(technical_matches(scoped, related_bugs, log_analysis, RELATED, diagnosis=True))
        component = str(triage.get("affected_component") or report.get("component") or "").lower()
        relevant.sort(key=lambda r: (str((r.get("metadata") or {}).get("component") or "").lower() == component,
                                     float(r["similarity_score"])), reverse=True)
        exception = log_analysis.get("exception_type")
        error_message = log_analysis.get("error_message")
        failure_point = log_analysis.get("failure_point") or {}
        exception_lower = str(exception or "").lower()
        hypotheses = []

        rules = [
            ("falsey callback", "A truthiness fallback may discard a supplied callable", "False-valued callback ignored"),
            ("mutating lookup", "A missing-key read may mutate the mapping by initializing a default", "Lookup changes the key set"),
            ("invalid size", "Size validation may occur after iterator consumption or slicing", "Zero-sized partition"),
            ("nullpointer", "Missing null/invalid-object guard or stale object reference", "Null or pointer-style failure evidence"),
            ("keyerror", "Missing dictionary/map key check before lookup", "Missing key lookup evidence"),
            ("indexerror", "Unchecked sequence bounds or empty collection access", "Index out-of-bounds evidence"),
            ("timeout", "Timeout, retry, or deadline handling is insufficient", "Timeout/retry symptoms"),
            ("pool exhausted", "Connection/resource pool lifecycle is exhausted or not released", "Resource exhaustion symptoms"),
            ("memory leak", "State cleanup or memory retention is retaining an invalid resource", "Memory or state-retention symptoms"),
            ("authenticationerror", "Session or authentication state validation is incorrect", "Authentication failure evidence"),
            ("permission", "Insufficient authorization or filesystem/service permission configuration", "Permission error evidence"),
            ("filenotfound", "Expected file or configuration path does not exist or is misresolved", "Missing file path evidence"),
            ("zerodivision", "Missing zero-denominator guard before arithmetic division", "Division by zero evidence"),
            ("jsondecode", "Malformed or unexpected payload format during JSON deserialization", "JSON parsing failure evidence"),
            ("unicode", "Character encoding mismatch or non-UTF-8 input handling", "Encoding/decoding failure evidence"),
            ("race condition", "Concurrent state changes may expose an ordering or synchronization defect", "Concurrency or race-condition evidence"),
            ("deadlock", "Lock acquisition order or unclosed transaction causes deadlock", "Deadlock symptoms"),
        ]
        clues = signals(exception_lower + " " + str(error_message or "")) or signals(combined)
        if not clues or clues == {"key"}:
            specific = signals(combined) & {"falsey callback", "mutating lookup", "invalid size"}
            clues = specific or clues
        if "pool" in clues:
            clues.discard("timeout")
        aliases = {"division": "zerodivision", "pool": "pool exhausted", "session": "authenticationerror",
                   "null": "nullpointer", "key": "keyerror", "bounds": "indexerror", "memory": "memory leak",
                   "file": "filenotfound"}
        code = report.get("source_code") or ""
        divisor = None
        if code and len(code) < 50000:
            try:
                divisions = [n for n in ast.walk(ast.parse(code)) if isinstance(n, ast.BinOp)
                             and isinstance(n.op, (ast.Div, ast.FloorDiv, ast.Mod))]
                if len(divisions) == 1:
                    rhs = divisions[0].right
                    if isinstance(rhs, ast.Name):
                        divisor = rhs.id
                    if isinstance(rhs, ast.Constant) and rhs.value == 0:
                        clues.add("division")
                        divisor = "literal zero"
            except (SyntaxError, ValueError, RecursionError):
                pass
        markers = {aliases.get(k, k) for k in clues}
        for marker, hypothesis, evidence in rules:
            if marker not in markers and (markers or not re.search(r"\b" + marker, combined + " " + exception_lower)):
                continue
            source_hint = f". Inspect denominator {divisor}." if marker == "zerodivision" and divisor else ""
            if marker == "authenticationerror" and "500" in combined and "raise " in code and "expir" in code.lower():
                hypothesis = "Session expiry is detected but the exception may reach the HTTP boundary without an authentication response"
                source_hint = ". Check the exception handler for the protected route."
            support = [bool(exception), bool(error_message), bool(failure_point.get("line_number")),
                       bool(source_hint), marker in markers, bool(relevant)]
            hypotheses.append({
                "hypothesis": hypothesis + source_hint,
                "explanation": f"{evidence} in submitted material. " + (
                    "Compatible historical evidence is listed separately." if relevant else "No compatible historical evidence."),
                "confidence_score": round((1 + sum(support)) / (2 + len(support)), 2),
            })
        hypotheses.sort(key=lambda h: -h["confidence_score"])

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
            "source": (item.get("metadata") or {}).get("source"),
            "source_url": (item.get("metadata") or {}).get("source_url"),
            "confirmed_root_cause": (item.get("metadata") or {}).get("confirmed_root_cause"),
            "similarity_score": item.get("similarity_score"),
        } for item in relevant[:5]]
        historical_ids = [str(item.get("bug_id")) for item in relevant[:5] if item.get("bug_id")]
        confidence = max((float(item["confidence_score"]) for item in unique), default=0.0)
        status = "completed" if unique and relevant else ("insufficient_evidence" if not unique and not relevant else "partial")
        if not unique:
            status = "insufficient_evidence"

        location_parts = [
            part for part in [
                failure_point.get("file_name"),
                failure_point.get("class_name"),
                failure_point.get("method_name"),
                f"line {failure_point['line_number']}" if failure_point.get("line_number") else None,
            ] if part
        ]
        explanation = (
            "Insufficient historical or diagnostic evidence was available to form a reliable root cause hypothesis."
            if status == "insufficient_evidence"
            else "Probable causes are distinguished from retrieval evidence and are presented as hypotheses, not confirmed diagnoses."
        )

        return {
            "agent": self.name,
            "status": status,
            "root_cause_hypotheses": unique,
            "confidence_score": round(confidence, 2),
            "explanation": explanation,
            "supporting_evidence": supporting_evidence,
            "historical_bug_ids": historical_ids,
            "reasoning": {
                "retrieved_historical_evidence": supporting_evidence,
                "agent_generated_reasoning": [
                    f"Exception: {exception}" if exception else "No exception type detected",
                    f"Error: {error_message}" if error_message else "No error message extracted",
                    f"Failure location: {' · '.join(location_parts)}" if location_parts else "No failure location extracted",
                    f"Affected component: {triage.get('affected_component') or report.get('component') or 'General'}",
                ],
                "inferred_hypotheses": unique,
            },
        }
