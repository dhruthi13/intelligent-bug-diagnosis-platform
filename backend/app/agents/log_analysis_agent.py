from __future__ import annotations

import re
from typing import Any, Dict

from app.agents.base_agent import BaseAgent


class LogAnalysisAgent(BaseAgent):
    name = "log-analysis-agent"

    def analyze(self, report: Dict[str, Any], **kwargs: Any) -> Dict[str, Any]:
        logs = str(report.get("error_logs") or "").strip()
        stack_trace = str(report.get("stack_trace") or "").strip()
        combined = "\n".join(part for part in [logs, stack_trace] if part)
        if not combined:
            return {
                "exception_type": None,
                "error_message": None,
                "failure_point": {
                    "file_name": None,
                    "class_name": None,
                    "method_name": None,
                    "line_number": None,
                },
                "affected_code_path": [],
                "confidence_score": 0.0,
            }

        exception_type = None
        error_message = None
        lines = [line.strip() for line in combined.splitlines() if line.strip()]

        # Java / JavaScript / .NET style: "ExceptionName: message"
        for line in reversed(lines):
            java_match = re.search(
                r"(?:^|(?:Caused by:\s*))([A-Za-z_$][\w.$]*(?:Exception|Error|Throwable|Fault|Failure))(?::\s*(.+))?",
                line,
                re.I,
            )
            if java_match:
                exception_type = java_match.group(1).split(".")[-1]
                error_message = (java_match.group(2) or "").strip() or None
                break

            db_match = re.search(
                r"(?:([A-Za-z][A-Za-z0-9_]*(?:Error|Exception)|SQL(?:STATE)?\s*[A-Za-z0-9_-]*))(?::|\s+-)\s*(.+)",
                line,
                re.I,
            )
            if db_match:
                exception_type = db_match.group(1).strip()
                error_message = db_match.group(2).strip()
                break

        # Python style: "Module.ErrorName: message" or "ErrorName: message"
        if not exception_type:
            for line in reversed(lines):
                py_match = re.search(r"(?:^|\s)([A-Za-z_][\w]*(?:Error|Exception))(?:\s*:\s*(.*))?$", line)
                if py_match:
                    exception_type = py_match.group(1)
                    error_message = (py_match.group(2) or "").strip() or None
                    break

        if not error_message:
            for line in lines:
                if re.search(r"\b(error|exception|failed|failure|timeout|denied|exhausted)\b", line, re.I):
                    cleaned = re.sub(
                        r"^\s*(?:[A-Z0-9._-]+\s+)?(?:ERROR|SEVERE|FATAL|WARN(?:ING)?|INFO)?\s*[:\-]?\s*",
                        "",
                        line,
                        flags=re.I,
                    )
                    if ":" in cleaned:
                        prefix, remainder = cleaned.split(":", 1)
                        if exception_type and prefix.strip().lower() == exception_type.lower():
                            cleaned = remainder.strip()
                    error_message = cleaned[:500].strip() or None
                    break

        file_name = None
        class_name = None
        method_name = None
        line_number = None
        code_path = []

        for line in lines:
            py_match = re.search(r'File\s+"([^"]+)",\s+line\s+(\d+)(?:,\s+in\s+([^\s]+))?', line)
            if py_match:
                file_name = py_match.group(1).replace("\\", "/").split("/")[-1]
                line_number = int(py_match.group(2))
                method_name = py_match.group(3)
                break

            java_match = re.search(r"at\s+(?:([\w.$]+)\.([\w$<>]+))\(([^:()]+(?:\.java|\.kt|\.scala)):(\d+)\)", line)
            if java_match:
                class_name = java_match.group(1)
                method_name = java_match.group(2)
                file_name = java_match.group(3).replace("\\", "/").split("/")[-1]
                line_number = int(java_match.group(4))
                break

            node_match = re.search(r"at\s+(?:(.+?)\s+\()?([^()\s]+):(\d+):\d+\)?$", line)
            if node_match:
                method_name = node_match.group(1).strip() if node_match.group(1) else None
                file_name = node_match.group(2).replace("\\", "/").split("/")[-1]
                line_number = int(node_match.group(3))
                break

            generic_match = re.search(r"([A-Za-z_][\w./\\-]+\.(?:py|java|js|ts|cs|php|rb|go|kt))[:\(](\d+)", line)
            if generic_match:
                file_name = generic_match.group(1).replace("\\", "/").split("/")[-1]
                line_number = int(generic_match.group(2))
                break

        for line in lines:
            py_method = re.search(r",\s+in\s+([A-Za-z_][\w]*)", line)
            java_method = re.search(r"at\s+(?:[\w.$]+\.)+([\w$<>]+)\(", line)
            node_method = re.search(r"at\s+(?:(.+?)\s+\()?[^()\s]+:\d+:\d+\)?$", line)
            method = None
            if py_method:
                method = py_method.group(1)
            elif java_method:
                method = java_method.group(1)
            elif node_method and node_method.group(1):
                method = node_method.group(1).strip()
            if method and method not in code_path:
                code_path.append(method)

        evidence = 0
        if exception_type:
            evidence += 1
        if error_message:
            evidence += 1
        if file_name:
            evidence += 1
        if method_name:
            evidence += 1
        if line_number:
            evidence += 1
        if code_path:
            evidence += 1
        confidence = round(0.20 + evidence * 0.12, 2)
        if combined and evidence == 0:
            confidence = 0.20

        confidence = min(confidence, 0.95)
        return {
            "exception_type": exception_type,
            "error_message": error_message,
            "failure_point": {
                "file_name": file_name,
                "class_name": class_name,
                "method_name": method_name,
                "line_number": line_number,
            },
            "affected_code_path": code_path,
            "confidence_score": confidence,
        }
