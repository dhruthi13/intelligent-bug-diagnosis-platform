import difflib
import re
from typing import Any, Dict, List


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
        "corrected_code": 'def average(values):\n    if not values:\n        raise ValueError("values must not be empty")\n    return sum(values) / len(values)\n',
        "explanation": "The corrected implementation fails with an actionable validation error instead of an incidental division exception.",
        "changes": ["Added an empty-list validation", "Raised ValueError with a clear message"],
        "validation_steps": ["Test an empty list", "Test a populated list", "Confirm the ValueError message"],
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
        "original_code": 'SELECT * FROM users WHERE username = "' + username + '";',
        "defect_type": "SQL injection",
        "corrected_code": 'SELECT * FROM users WHERE username = :username;',
        "explanation": "The parameter placeholder keeps untrusted input out of SQL syntax.",
        "changes": ["Removed string concatenation", "Added a named parameter"],
        "validation_steps": ["Pass normal username", "Pass quote/injection payload", "Verify prepared-statement parameter binding"],
    },
]


class CodeFixService:
    def list_presets(self) -> List[Dict[str, Any]]:
        return PRESETS

    def generate(self, payload: Dict[str, Any], rag_service: Any = None) -> Dict[str, Any]:
        language = str(payload.get("language") or "Unknown")
        preset_id = payload.get("preset_id")
        preset = next((item for item in PRESETS if item["id"] == preset_id), None)
        if preset is None:
            text = " ".join([
                str(payload.get("title") or ""),
                str(payload.get("description") or ""),
                str(payload.get("error_message") or ""),
            ]).lower()
            preset = next((
                item for item in PRESETS
                if item["language"].lower() == language.lower()
                and any(term in text for term in [item["defect_type"].lower(), "null", "zero", "inject", "resource", "validation"])
            ), None)

        original_code = str(payload.get("original_code") or "")
        if preset:
            corrected_code = preset["corrected_code"]
            status = "completed"
            explanation = preset["explanation"]
            changes = preset["changes"]
            validation_steps = preset["validation_steps"]
            defect_type = preset["defect_type"]
            if original_code:
                defect_type = str(payload.get("error_message") or preset["defect_type"])
                explanation = preset["explanation"] + " Applied to the supplied defect context as a proposed example, not a verified repository patch."
        else:
            corrected_code = ""
            status = "insufficient_evidence"
            explanation = "A complete, reliable code correction cannot be produced without source code or a recognized defect pattern."
            changes = []
            validation_steps = ["Supply the relevant complete function or file", "Confirm the exact error and stack trace", "Run the project's existing tests"]
            defect_type = str(payload.get("error_message") or "Unspecified defect")

        historical_matches = []
        if rag_service is not None:
            try:
                query = " ".join(filter(None, [payload.get("title"), payload.get("description"), payload.get("error_message")]))
                if query:
                    historical_matches = rag_service.search(query, limit=3).get("results", [])
            except Exception:
                historical_matches = []

        diff = self.generate_diff(original_code or preset["original_code"] if preset else original_code, corrected_code)
        return {
            "status": status,
            "language": language,
            "defect_type": defect_type,
            "affected_file": payload.get("affected_file"),
            "line_number": payload.get("line_number"),
            "original_code": original_code or (preset["original_code"] if preset else ""),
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
        return "".join(difflib.unified_diff(original, corrected, fromfile="before", tofile="after"))
