import ast
import difflib
import re
from typing import Any, Dict, List

from app.services.python_corrections import propose_python


PRESETS: List[Dict[str, Any]] = [
    {
        "id": "python-null",
        "language": "Python",
        "title": "Null-like user object causes AttributeError",
        "description": "The profile lookup may return None before profile.name is accessed.",
        "original_code": 'def get_display_name(profile):\n    return profile.name\n',
        "defect_type": "AttributeError / missing null validation",
        "corrected_code": 'def get_display_name(profile):\n    if profile is None:\n        return "Unknown"\n    return profile.name\n',
        "explanation": "The original code assumes a lookup always succeeds. The corrected code validates the missing-object case.",
        "changes": ["Added a None guard", "Defined a safe fallback value"],
        "validation_steps": ["Test profile=None", "Test profile with a name", "Verify callers handle 'Unknown'"],
    },
    {
        "id": "python-div-zero",
        "language": "Python",
        "title": "Average calculation divides by zero",
        "description": "The average is computed when values may be empty.",
        "original_code": "def average(values):\n    return sum(values) / len(values)\n",
        "defect_type": "ZeroDivisionError",
        "corrected_code": 'def average(values):\n    if not values:\n        return None\n    return sum(values) / len(values)\n',
        "explanation": "An empty collection has no average. Return None before dividing by its length.",
        "changes": ["Added an empty-list validation", "Return None for empty input"],
        "validation_steps": ["Test an empty list", "Test a populated list", "Confirm empty input returns None"],
    },
    {
        "id": "java-null-pointer",
        "language": "Java",
        "title": "NullPointerException during profile lookup",
        "description": "The profile result can be null before getName is called.",
        "original_code": 'class UserService {\n    String name(Profile profile) {\n        return profile.getName();\n    }\n}\n',
        "defect_type": "NullPointerException",
        "corrected_code": 'class UserService {\n    String name(Profile profile) {\n        if (profile == null) {\n            return "Unknown";\n        }\n        return profile.getName();\n    }\n}\n',
        "explanation": "The null check prevents dereferencing an unavailable profile.",
        "changes": ["Added a Java null guard", "Added an explicit fallback name"],
        "validation_steps": ["Pass null", "Pass a valid profile", "Run UserService unit tests"],
    },
    {
        "id": "java-index",
        "language": "Java",
        "title": "Array index can exceed array bounds",
        "description": "The requested index is not checked before array access.",
        "original_code": "int item = values[index];",
        "defect_type": "ArrayIndexOutOfBoundsException",
        "corrected_code": 'if (index < 0 || index >= values.length) {\n    throw new IllegalArgumentException("index out of bounds");\n}\nint item = values[index];',
        "explanation": "Bounds are validated before indexed access.",
        "changes": ["Added lower and upper bounds checks", "Added a clear argument exception"],
        "validation_steps": ["Test negative index", "Test index equal to length", "Test valid index"],
    },
    {
        "id": "javascript-null",
        "language": "JavaScript",
        "title": "User address access throws when user is null",
        "description": "Session lookup can return null before nested properties are read.",
        "original_code": "const city = user.address.city;",
        "defect_type": "TypeError / null reference",
        "corrected_code": "const city = user?.address?.city ?? 'Unknown';",
        "explanation": "Optional chaining skips missing intermediate objects and nullish coalescing supplies a fallback.",
        "changes": ["Replaced direct nested access", "Added a default city"],
        "validation_steps": ["Test null user", "Test missing address", "Test complete address"],
    },
    {
        "id": "typescript-validation",
        "language": "TypeScript",
        "title": "Unchecked request data reaches a handler",
        "description": "External input is accepted without runtime validation.",
        "original_code": "function saveUser(input: any) {\n  return users.push(input);\n}",
        "defect_type": "Missing validation",
        "corrected_code": 'type SaveUserInput = { name: string };\n\nfunction saveUser(input: unknown) {\n  if (typeof input !== "object" || input === null || typeof (input as SaveUserInput).name !== "string") {\n    throw new TypeError("name is required");\n  }\n  return users.push(input as SaveUserInput);\n}',
        "explanation": "The handler validates runtime shape instead of relying only on a static type.",
        "changes": ["Changed input to unknown", "Added runtime validation", "Retained a typed value after validation"],
        "validation_steps": ["Test null input", "Test missing name", "Test valid input"],
    },
    {
        "id": "c-div-zero",
        "language": "C",
        "title": "Division by zero in C",
        "description": "The divisor is not checked before integer division.",
        "original_code": "int result = numerator / divisor;",
        "defect_type": "Division by zero",
        "corrected_code": 'if (divisor == 0) {\n    return -1;\n}\nint result = numerator / divisor;',
        "explanation": "A divisor guard prevents undefined behavior.",
        "changes": ["Added zero-divisor validation", "Returned an explicit error status"],
        "validation_steps": ["Test zero divisor", "Test non-zero divisor", "Check result error status"],
    },
    {
        "id": "cpp-resource",
        "language": "C++",
        "title": "File resource is not released safely",
        "description": "Manual file handles can leak when the function exits early.",
        "original_code": "FILE* file = fopen(path, \"r\");\n// read file\nfclose(file);",
        "defect_type": "Resource leak",
        "corrected_code": '#include <fstream>\n#include <string>\n\nstd::string readFile(const char* path) {\n    std::ifstream file(path);\n    if (!file) {\n        throw std::runtime_error("unable to open file");\n    }\n    return std::string((std::istreambuf_iterator<char>(file)), std::istreambuf_iterator<char>());\n}',
        "explanation": "RAII closes the stream automatically on normal or exceptional exits.",
        "changes": ["Replaced manual FILE ownership", "Used std::ifstream RAII", "Added open failure validation"],
        "validation_steps": ["Test missing file", "Test valid file", "Verify no leak during exception paths"],
    },
    {
        "id": "csharp-null",
        "language": "C#",
        "title": "Null reference exception in C#",
        "description": "A nullable customer is dereferenced directly.",
        "original_code": "var name = customer.Name;",
        "defect_type": "NullReferenceException",
        "corrected_code": 'var name = customer?.Name ?? "Unknown";',
        "explanation": "The null-conditional and fallback operators return a safe value.",
        "changes": ["Added null-safe access", "Provided an unknown-name fallback"],
        "validation_steps": ["Test null customer", "Test customer with Name", "Test customer with null Name"],
    },
    {
        "id": "sql-injection",
        "language": "SQL",
        "title": "SQL query is vulnerable to injection",
        "description": "User input is concatenated into a SQL statement.",
        "original_code": 'SELECT * FROM users WHERE username = "\\"\'" || username_input || "\'";',
        "defect_type": "SQL injection",
        "corrected_code": 'SELECT * FROM users WHERE username = :username;',
        "explanation": "The parameter placeholder keeps untrusted input out of SQL syntax.",
        "changes": ["Removed string concatenation", "Added a named parameter"],
        "validation_steps": ["Pass normal username", "Pass quote/injection payload", "Verify prepared-statement parameter binding"],
    },
]


class CodeFixService:
    @staticmethod
    def accepts_provider_code(language: str, source: str, corrected: str) -> bool:
        if not isinstance(corrected, str) or not corrected.strip() or corrected == source:
            return False
        if language.lower() != "python":
            return True
        # Validate without running model output. Preserve declarations and unrelated functions.
        def definitions(tree):
            return [(type(n), n.name, ast.dump(n.args) if hasattr(n, "args") else None)
                    for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))]
        try:
            compile(corrected, "<provider proposal>", "exec", dont_inherit=True)
            after = ast.parse(corrected)
        except (ValueError, SyntaxError, RecursionError, OverflowError):
            return False
        try:
            before = ast.parse(source)
        except (ValueError, SyntaxError, RecursionError, OverflowError):
            # A syntax error may prevent parsing the original declarations.
            names = re.findall(r"(?m)^\\s*(?:async\\s+)?(?:def|class)\\s+(\\w+)", source)
            return sorted(names) == sorted(name for _, name, _ in definitions(after))
        if definitions(before) != definitions(after) or ast.dump(before) == ast.dump(after):
            return False
        functions = (ast.FunctionDef, ast.AsyncFunctionDef)
        old = [ast.dump(n) for n in before.body if isinstance(n, functions)]
        new = [ast.dump(n) for n in after.body if isinstance(n, functions)]
        return len(old) == len(new) and sum(a != b for a, b in zip(old, new)) <= 1

    def list_presets(self) -> List[Dict[str, Any]]:
        return PRESETS

    def generate(self, payload: Dict[str, Any], rag_service: Any = None) -> Dict[str, Any]:
        language = str(payload.get("language") or "Unknown")
        original_code = payload.get("original_code") or ""
        mode = payload.get("input_mode") or ("preset" if payload.get("preset_id") else "custom")
        preset_id = payload.get("preset_id") if mode == "preset" else None
        preset = next((item for item in PRESETS if item["id"] == preset_id), None)
        if preset and language == "Unknown":
            language = preset["language"]
        proposal = None
        if preset and language.casefold() == preset["language"].casefold():
            # Only legacy preset-only requests may omit source. Never replace edited code.
            if payload.get("original_code") is None:
                original_code = preset["original_code"]
            if original_code == preset["original_code"]:
                proposal = preset

        if language.casefold() == "python":
            if proposal and (payload.get("expected_behavior")
                             or any(payload.get(k) and payload[k] != preset[field] for k, field in
                                    (("description", "description"), ("error_message", "defect_type")))):
                # The user's requirements can override the example's default fallback.
                proposal = None
                payload = {**payload, "error_message": payload.get("error_message") or preset["defect_type"]}
            if not proposal:
                proposal = propose_python(original_code, payload)

        if proposal:
            corrected_code = proposal["corrected_code"]
            status = "completed"
            explanation = proposal["explanation"]
            changes = proposal["changes"]
            validation_steps = proposal["validation_steps"]
            defect_type = proposal["defect_type"]
        else:
            corrected_code = ""
            status = "insufficient_evidence"
            explanation = ("No supported correction could be identified for the supplied code and defect. No changes proposed."
                           if original_code.strip() else "Supply the relevant source code to generate a correction.")
            changes = []
            validation_steps = ["Confirm the failing line and error message against the supplied source."]
            defect_type = payload.get("error_message") or "Unspecified defect"

        historical_matches = []
        if rag_service is not None:
            try:
                query = " ".join(filter(None, [payload.get("title"), payload.get("description"), payload.get("error_message")]))
                if query:
                    historical_matches = rag_service.search(query, limit=3).get("results", [])
            except Exception:
                historical_matches = []

        diff = self.generate_diff(original_code, corrected_code) if corrected_code else ""
        return {
            "status": status,
            "language": language,
            "defect_type": defect_type,
            "affected_file": payload.get("affected_file"),
            "line_number": payload.get("line_number"),
            "original_code": original_code,
            "corrected_code": corrected_code,
            "unified_diff": diff,
            "explanation": explanation,
            "changes": changes,
            "validation_steps": validation_steps,
            "historical_evidence": [
                {
                    "bug_id": item.get("bug_id"),
                    "title": item.get("title"),
                    "resolution": item.get("resolution"),
                    "similarity_score": item.get("similarity_score"),
                }
                for item in historical_matches
            ],
            "is_proposed": True,
        }

    def generate_diff(self, original_code: str, corrected_code: str) -> str:
        original = original_code.splitlines(keepends=True)
        corrected = corrected_code.splitlines(keepends=True)
        lines = difflib.unified_diff(original, corrected, fromfile="before", tofile="after")
        return "".join(
            line.rstrip("\r\n") + "\n" if line.endswith(("\r", "\n"))
            else line + "\n\\ No newline at end of file\n"
            for line in lines
        )
