"""Evidence shared by retrieval consumers. Semantic similarity alone cannot justify a fix."""
import re


# Calibration probes and original labeled related pairs are in benchmarks and tests.
RELATED = 0.56
LIKELY = 0.80


def signals(text):
    patterns = {
        "division": r"zerodivision|division by zero|divide by zero|zero denominator",
        "pool": r"connection pool|database pool|pool (?:is )?exhaust|pool timeout",
        "null": r"nullpointer|nullreference|nonetype|cannot read propert\w+ of (?:null|undefined)|null (?:reference|profile|object)",
        "key": r"keyerror|missing (?:dictionary |map )?key",
        "bounds": r"indexerror|out of bounds|index out of range",
        "session": r"expired session|session expired|invalid session|expired token|authenticationerror",
        "deadlock": r"deadlock",
        "memory": r"memoryerror|out of memory|memory leak",
        "timeout": r"timeout|timed out",
        "file": r"filenotfound|no such file",
    }
    found = {name for name, pattern in patterns.items() if re.search(pattern, text, re.I)}
    if re.search(r"\b(?:falsey|falsy)\b", text, re.I) and re.search(r"callable|callback|validator", text, re.I):
        found.add("falsey callback")
    if re.search(r"membership|lookup|read", text, re.I) and re.search(
            r"(?:inserts?|creates?|adds?|invent\w*) (?:an? |the )?(?:absent |missing |new |phantom )?key", text, re.I):
        found.add("mutating lookup")
    if re.search(r"(?:zero|0)[ -](?:chunk|batch|window|step|slice) size|(?:chunk|batch|window|slice) size (?:of )?(?:zero|0)\b", text, re.I):
        found.add("invalid size")
    return found


def boundary_conflict(left, right):
    # A zero-sized input alone does not imply division by zero.
    empty = r"\b(?:(?:zero|0) (?:days?|items?|records?|rows?|elements?)|empty (?:list|input|collection))\b"
    infra = r"\b(?:timeout|timed out|deadlock|connection refused|out of memory)\b"
    def trigger(text):
        return bool(re.search(empty, text, re.I)), bool(re.search(infra, text, re.I))
    return {trigger(left), trigger(right)} == {(True, False), (False, True)}


def technical_matches(report, items, log, threshold, *, diagnosis=False):
    current = " ".join(str(report.get(k) or "") for k in ("title", "description", "error_logs", "stack_trace"))
    exception = (log or {}).get("exception_type") or ""
    focus = signals(exception + " " + str((log or {}).get("error_message") or "")) or signals(current)
    focus.update(signals(current) & {"falsey callback", "mutating lookup", "invalid size"})
    if focus == {"timeout"} and "pool" in signals(current):
        focus.add("pool")
    for item in items:
        if not isinstance(item, dict) or not item.get("bug_id") or item["bug_id"] == report.get("bug_id"):
            continue
        meta = item.get("metadata") or {}
        if not isinstance(meta, dict) or (diagnosis and meta.get("source") == "submitted"):
            continue
        try:
            score = float(item.get("similarity_score"))
        except (ValueError, TypeError):
            continue
        if not threshold <= score <= 1:
            continue
        other = meta.get("exception_type")
        text = " ".join(str(v or "") for v in (item.get("title"), item.get("description"), other,
                                              meta.get("error_logs"), meta.get("confirmed_root_cause")))
        if not diagnosis and boundary_conflict(current, text):
            continue
        clues = signals(text)
        related_timeout = not diagnosis and focus == {"timeout"} and "pool" in clues
        if focus and clues and not focus.intersection(clues) and not related_timeout:
            continue
        if exception and other and exception != other and not focus.intersection(clues):
            continue
        if diagnosis:
            # A shared symptom cannot support a remedy for a different failure boundary.
            component = str(report.get("component") or "").casefold()
            previous = str(meta.get("component") or "").casefold()
            if component not in ("", "unknown", "general") and previous not in ("", "unknown", "general") and previous != component and not focus.intersection(clues):
                continue
            if "division" in focus and "division" not in clues:
                continue
            if not (focus.intersection(clues) or (exception and exception == other)):
                continue
            resolution = signals(str(item.get("resolution") or ""))
            if resolution and focus and not resolution.intersection(focus):
                continue
        yield item

