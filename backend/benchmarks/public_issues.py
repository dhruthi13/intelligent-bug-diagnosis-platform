"""Collect a bounded, local-only issue snapshot. Run from backend."""
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "data/private_issues"
SOURCES = {"mozilla": ("mozilla/pdf.js", "regression"),
           "eclipse": ("eclipse-jdt/eclipse.jdt.core", "bug"),
           "apache": ("apache/arrow", "Type: bug")}


def fetch():
    CACHE.mkdir(exist_ok=True)
    for project, (repo, label) in SOURCES.items():
        records = {}
        scanned = rejected = 0
        for page in range(1, 11 if project == "apache" else 2):
            params = urlencode(dict(labels=label, state="closed", per_page=100, page=page,
                                    sort="created", direction="desc"))
            url = f"https://api.github.com/repos/{repo}/issues?{params}"
            try:
                with urlopen(Request(url, headers={"User-Agent": "AcademicDefectStudy"}), timeout=45) as response:
                    issues = json.load(response)
            except OSError as exc:
                print(project, page, exc, flush=True)
                break
            for issue in issues:
                scanned += 1
                if "pull_request" in issue or not issue.get("title") or issue.get("state_reason") == "not_planned":
                    rejected += 1
                    continue
                number = issue["number"]
                text = (issue.get("body") or "")[:1800]
                text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
                text = re.sub(r"https?://\S+|\S+@\S+|(?i:bearer|password|token|api_key)\s*[:= ]\s*\S+", "[removed]", text)
                labels = [l["name"] for l in issue["labels"]]
                records[number] = dict(bug_id=f"GH-{project.upper()}-{number}", original_id=str(number),
                    summary=issue["title"], description=text, product=repo, status=issue["state"],
                    source=f"github_{project}", source_url=issue["html_url"], created_at=issue["created_at"],
                    modified_at=issue["updated_at"], resolution_status=issue.get("state_reason") or "unknown",
                    component=next((l.split(":",1)[1].strip() for l in labels if l.lower().startswith("component:")), ""),
                    error_logs="\n".join(l for l in text.splitlines() if re.search(r"\w+(Error|Exception):", l)),
                    stack_trace="\n".join(l for l in text.splitlines() if re.match(r'\s*(at \w.*:\d+|File ".*", line \d+)', l)))
            print(project, page, scanned, len(records), flush=True)
            if len(issues) < 100 or len(records) >= 1000:
                break
        if records:
            (CACHE / (project + ".json")).write_text(json.dumps(dict(scanned=scanned, rejected=rejected,
                records=list(records.values()))), encoding="utf8")


def batches():
    for name in SOURCES:
        file = CACHE / (name + ".json")
        if file.exists():
            yield name, json.loads(file.read_text(encoding="utf8"))


if __name__ == "__main__":
    if sys.argv[1:] == ["fetch"]:
        fetch()
    elif sys.argv[1:] == ["index"]:
        from app.services.rag_service import HistoricalBugRAG
        rag = HistoricalBugRAG()
        for name, batch in batches():
            target = name + "_bug_reports"
            result = rag.import_records(batch["records"], target)
            print(name, result, rag.get_stats(target), flush=True)
    else:
        raise SystemExit("Use fetch or index")
