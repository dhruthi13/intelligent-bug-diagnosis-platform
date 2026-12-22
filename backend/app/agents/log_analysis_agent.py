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
                "status": "insufficient_evidence",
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
                "notes": "No error logs or stack trace were provided.",
            }

        exception_type = None
        error_message = None
        lines = [line.strip() for line in combined.splitlines() if line.strip()]

        chains = [i for i, line in enumerate(lines) if line.startswith(("Caused by:", "Traceback ("))]
        if chains and (len(chains) > 1 or lines[chains[-1]].startswith("Caused by:")):
            lines = lines[chains[-1]:]
        for line in reversed(lines):
            cleaned_line = re.sub(
                r"^(?:\[?\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:[.,]\d+)?Z?\]?\s+)?"
                r"(?:\[?(?:ERROR|SEVERE|FATAL|CRITICAL|WARN(?:ING)?|INFO|DEBUG)\]?[:\s-]+)?",
                "",
                line,
                flags=re.I,
            ).strip()

            if re.match(r"ERROR\s+\d+\s*\(", line):
                cleaned_line = line
            # Go panic: "panic: runtime error: index out of range" or "panic: nil pointer"
            go_panic = re.match(r"^panic:\s*(.+)$", cleaned_line, re.I)
            if go_panic:
                exception_type = "Panic"
                error_message = go_panic.group(1).strip() or None
                break

            # C/C++ signals: "Segmentation fault (core dumped)" or "SIGSEGV"
            cpp_sig = re.search(r"\b(Segmentation fault|SIGSEGV|SIGABRT|Bus error|core dumped)\b", cleaned_line, re.I)
            if cpp_sig:
                exception_type = "SegmentationFault" if "seg" in cpp_sig.group(1).lower() else cpp_sig.group(1)
                error_message = cleaned_line
                break

            # Java / JS / .NET / Python exception lines: "pkg.FooException: msg" or "Caused by: FooError: msg"
            java_match = re.search(
                r"(?:^|(?:Caused by:\s*))([A-Za-z_$][\w.$]*(?:Exception|Error|Throwable|Fault|Failure|Rejection|Warning))(?::\s*(.+))?$",
                cleaned_line,
                re.I,
            )
            if java_match:
                exception_type = java_match.group(1).split(".")[-1]
                error_message = (java_match.group(2) or "").strip() or None
                break

            # Database / SQL error patterns: "SQLSTATE[HY000]: ..." or "ERROR 1064 (42000): ..."
            db_match = re.search(
                r"(?:([A-Za-z][A-Za-z0-9_]*(?:Error|Exception)|SQLSTATE\[[A-Za-z0-9_-]+\]|SQL\s+ERROR\s*\d+|ERROR\s+\d+\s*\([^)]+\)))(?::|\s+-)\s*(.+)",
                cleaned_line,
                re.I,
            )
            if db_match:
                exception_type = db_match.group(1).strip()
                error_message = db_match.group(2).strip()
                break

        # Fallback Python style if not matched above
        if not exception_type:
            for line in reversed(lines):
                py_match = re.search(r"(?:^|\s)([A-Za-z_][\w]*(?:Error|Exception|Warning))(?:\s*:\s*(.*))?$", line)
                if py_match:
                    exception_type = py_match.group(1)
                    error_message = (py_match.group(2) or "").strip() or None
                    break

        if not error_message:
            for line in lines:
                if re.search(r"\b(error|exception|failed|failure|timeout|denied|exhausted|panic|fault)\b", line, re.I):
                    cleaned = re.sub(
                        r"^\s*(?:\[?\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:[.,]\d+)?Z?\]?\s*)?"
                        r"(?:[A-Z0-9._-]+\s+)?(?:ERROR|SEVERE|FATAL|WARN(?:ING)?|INFO)?\s*[:\-]?\s*",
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

            # C# / .NET: "at Namespace.Class.Method(...) in C:\path\File.cs:line 42"
            csharp_match = re.search(
                r"at\s+([\w.$]+)\.([\w$<>]+)\([^)]*\)\s+in\s+(.+?):line\s+(\d+)",
                line,
            )
            if csharp_match:
                class_name = csharp_match.group(1)
                method_name = csharp_match.group(2)
                file_name = csharp_match.group(3).replace("\\", "/").split("/")[-1]
                line_number = int(csharp_match.group(4))
                break

            # Java / Kotlin / Scala: "at com.app.AuthService.authenticate(AuthService.java:42)"
            java_match = re.search(r"at\s+(?:([\w.$]+)\.([\w$<>]+))\(([^:()]+(?:\.java|\.kt|\.scala)):(\d+)\)", line)
            if java_match:
                class_name = java_match.group(1)
                method_name = java_match.group(2)
                file_name = java_match.group(3).replace("\\", "/").split("/")[-1]
                line_number = int(java_match.group(4))
                break

            # Node.js / JS / TS: "at fn (/app/users.js:42:15)" or "at /app/users.ts:18:9"
            node_match = re.search(r"at\s+(?:(.+?)\s+\()?([^()\s]+\.(?:js|ts|mjs|cjs|jsx|tsx)):(\d+):\d+\)?$", line)
            if node_match:
                method_name = node_match.group(1).strip() if node_match.group(1) else None
                file_name = node_match.group(2).replace("\\", "/").split("/")[-1]
                line_number = int(node_match.group(3))
                break

            # Go / C / C++ / generic file:line: "src/main.go:42" or "handler.cpp:88"
            generic_match = re.search(r"([A-Za-z0-9_./\\-]+\.(?:py|java|js|ts|cs|php|rb|go|kt|c|cpp|cc|h|hpp|rs))[:\(](\d+)", line)
            if generic_match:
                file_name = generic_match.group(1).replace("\\", "/").split("/")[-1]
                line_number = int(generic_match.group(2))
                native = re.search(r"(?:\bin\s+|^#\d+\s+)([\w:~]+)\s*\([^)]*\)\s+at\s+", line)
                if native:
                    method_name = native[1]
                    code_path.append(method_name)
                break

            # Stack frame without file/line: "at ClassName.methodName()"
            bare_frame = re.search(r"at\s+([\w.$]+)\.([\w$<>]+)\([^)]*\)", line)
            if bare_frame and not method_name:
                class_name = bare_frame.group(1)
                method_name = bare_frame.group(2)
                break

        for line in lines:
            py_method = re.search(r",\s+in\s+([A-Za-z_][\w]*)", line)
            csharp_method = re.search(r"at\s+(?:[\w.$]+\.)+([\w$<>]+)\([^)]*\)\s+in\s+", line)
            java_method = re.search(r"at\s+(?:[\w.$]+\.)+([\w$<>]+)\(", line)
            node_method = re.search(r"at\s+(?:(.+?)\s+\()?[^()\s]+\.(?:js|ts|mjs|cjs|jsx|tsx):\d+:\d+\)?$", line)
            go_method = (
                re.search(r"^([A-Za-z_][\w./*-]+\.[A-Za-z_][\w*]*)\([^)]*\)\s*$", line)
                if ".go:" in combined
                else None
            )
            method = None
            if py_method:
                method = py_method.group(1)
            elif csharp_method:
                method = csharp_method.group(1)
            elif java_method:
                method = java_method.group(1)
            elif node_method and node_method.group(1):
                method = node_method.group(1).strip()
            elif go_method and not line.lower().startswith("panic:"):
                method = go_method.group(1).split(".")[-1]
            if method and method not in code_path:
                code_path.append(method)

        if file_name and file_name.endswith(".go") and code_path:
            method_name = code_path[0]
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
        confidence = round(evidence / 6, 2)

        confidence = min(confidence, 0.95)
        if evidence == 0:
            status = "insufficient_evidence"
            notes = "Logs were provided, but no recognizable exception or stack frame pattern was extracted."
        elif exception_type and (file_name or method_name or error_message):
            status = "completed"
            notes = "Exception and failure context extracted from supplied logs."
        else:
            status = "partial"
            notes = "Partial diagnostic details extracted; some stack frame fields were unavailable."

        return {
            "status": status,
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
            "notes": notes,
        }
