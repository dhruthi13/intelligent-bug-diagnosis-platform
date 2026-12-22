"""Authored examples. Expected labels are never passed to the classifier."""
DEMOS = [
    ("Report API fails on zero days", "Python", "API",
     "The reports endpoint fails with HTTP 500 when the requested day count is zero.",
     "Return HTTP 400 for zero days and preserve valid averages.", "Call /reports with days=0.",
     "def average(total, days):\n    return total / days",
     "ZeroDivisionError: division by zero", 'File "reports.py", line 2, in average',
     "high", "high", "denominator", "denominator", "The division uses days without checking zero.",
     ["days=0 returns 400", "total=9 and days=2 returns 4.5"]),
    ("Database pool exhausted on error", "Java", "Database",
     "All users lose database access after failed queries leak borrowed connections.",
     "Return the connection after success and failure.", "Force repeated query exceptions until the pool is exhausted.",
     "Connection c = pool.getConnection();\nrunQuery(c);\nc.close();",
     "java.sql.SQLException: connection pool exhausted", "at app.Dao.query(Dao.java:42)",
     "critical", "urgent", "pool", "release", "An exception skips close and retains the borrowed connection.",
     ["Connection returned after query throws", "Repeated failures do not exhaust the pool"]),
    ("Profile page fails for guests", "JavaScript", "Frontend",
     "The page fails when rendering a guest account with a null profile.",
     "Show Guest when the profile is missing.", "Open the profile page without a saved profile.",
     "function display(profile) { return profile.name; }",
     "TypeError: Cannot read properties of null (reading 'name')", "at display (/src/profile.js:8:4)",
     "high", "high", "null", "missing object", "display dereferences a null profile.",
     ["Null profile renders Guest", "Named profile retains its name"]),
    ("Expired session returns server error", "Python", "Authentication",
     "Authentication fails with HTTP 500 instead of rejecting an expired session.",
     "Return HTTP 401 and require reauthentication.", "Request a protected page after session expiry.",
     "def verify(session):\n    if session.expired:\n        raise AuthenticationError('expired session')",
     "AuthenticationError: expired session", 'File "auth.py", line 3, in verify',
     "high", "high", "session", "expiry", "The expiry exception has no translation to an HTTP 401 response.",
     ["Expired session rejected", "Current session accepted"]),
    ("Missing dictionary key fails import", "Python", "Import",
     "Import fails when a customer row lacks the required region key.",
     "Reject the row with a clear missing region error.", "Import a row without region.",
     "def region(row):\n    return row['region']",
     "KeyError: 'region'", 'File "importer.py", line 2, in region',
     "high", "high", "dictionary", "key", "Direct indexing assumes the region field exists.",
     ["Missing field rejected", "Present field returned unchanged"]),
]


def cases():
    for title, language, component, desc, expected, steps, source, logs, stack, severity, priority, cause, fix, reason, checks in DEMOS:
        yield dict(title=title, language=language, component=component, description=desc, expected_behavior=expected,
                   actual_behavior=logs, steps_to_reproduce=steps, source_code=source, error_logs=logs,
                   stack_trace=stack, project_name="Academic demonstration", environment="Local development"), dict(
                       severity=severity, priority=priority, component=component, exception_type=logs.split(":")[0].split(".")[-1],
                       cause=cause, action=fix, known_cause=reason, tests=checks, duplicate="New / No Significant Match")


# Independent supplemental test set. Unknown values explicitly labeled None are evaluated.
EXTRA = [
    ("Cosmetic alignment", "Frontend button alignment is wrong.", "", "", "low", "low", "Frontend", None, None, None, None, None, None, []),
    ("", "", "SIGSEGV", "#0 decode () at src/decode.c:72", "high", "high", "General", "SegmentationFault", "SIGSEGV", "decode.c", None, "decode", 72, ["decode"]),
    ("Render crash", "Renderer crashes in native code.", "Segmentation fault", "#1 View::draw () at view.cpp:4", "high", "high", "General", "SegmentationFault", "Segmentation fault", "view.cpp", None, "View::draw", 4, ["View::draw"]),
    ("Invoice screen fails", "Payment fails on receipt export.", "System.NullReferenceException: missing", r"at Pay.Export.Run() in C:\Pay\Export.cs:line 21", "high", "urgent", "Payment", "NullReferenceException", "missing", "Export.cs", "Pay.Export", "Run", 21, ["Run"]),
    ("Upload crash", "Upload crashes on a blank document.", "panic: runtime error: index out of range", "main.read()\nmain.go:82", "high", "high", "File Upload", "Panic", "runtime error: index out of range", "main.go", None, "read", 82, ["read"]),
    ("Query failure", "SQL query fails after deployment.", "ERROR 1064 (42000): syntax error", "", "high", "high", "Database", "ERROR 1064 (42000)", "syntax error", None, None, None, None, []),
    ("Endpoint timeout", "Endpoint fails in production.", "[ERROR] TimeoutError: deadline", "at fetchOrder (/src/api.ts:51:1)", "high", "urgent", "API", "TimeoutError", "deadline", "api.ts", None, "fetchOrder", 51, ["fetchOrder"]),
    ("Login crash", "Login fails after the redirect.", "noise\nERROR BadStateException: bad redirect", "at auth.Flow.open(Flow.java:13)", "high", "high", "Authentication", "BadStateException", "bad redirect", "Flow.java", "auth.Flow", "open", 13, ["open"]),
    ("Page fails", "Browser crashes while formatting input.", "TypeError: invalid digits", "at render (/main.js:3:2)", "high", "high", "Frontend", "TypeError", "invalid digits", "main.js", None, "render", 3, ["render"]),
    ("Unknown", "Sometimes something odd happens.", "???", "", "medium", "medium", "General", None, None, None, None, None, None, []),
    ("Job failure", "All users encounter an export crash.", "unexpected\nMysteryError: blank row", 'File "job.py", line 8, in send', "critical", "urgent", "General", "MysteryError", "blank row", "job.py", None, "send", 8, ["send"]),
]

