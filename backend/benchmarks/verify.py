"""Generate anonymous evidence in a disposable app copy with the real embedding model."""
import json
import os
from pathlib import Path
import secrets
import shutil
from statistics import median
import subprocess
import sys
import tempfile
from time import perf_counter

from benchmarks.cases import cases, EXTRA

HERE = Path(__file__).resolve().parent


def evaluate():
    from fastapi.testclient import TestClient
    from app.main import app
    from app.agents.agent_orchestrator import AgentOrchestrator
    from app.schemas.bug import BugCreate

    keys = "severity priority component exception_type error_message file_name class_name method_name line_number code_path".split()
    pipe = AgentOrchestrator()
    def fields(result):
        tri, log = result["triage_analysis"], result["log_analysis"]
        return dict(severity=tri["severity"], priority=tri["priority"], component=tri["affected_component"],
                    exception_type=log["exception_type"], error_message=log["error_message"],
                    code_path=log["affected_code_path"], **log["failure_point"])
    def assess(inputs, ignore_unlabeled=False):
        scores = {k:[] for k in keys}
        rows = []
        for case, expected in inputs:
            actual = fields(pipe.run(case))
            wrong = []
            for k in expected:
                if k not in scores or (ignore_unlabeled and expected[k] is None):
                    continue
                ok = actual[k] == expected[k]
                scores[k].append(ok)
                if not ok:
                    wrong.append(k)
            rows.append(dict(input=case, expected=expected, actual=actual, wrong=wrong))
        return dict(scores={k:[sum(v),len(v)] for k,v in scores.items()}, rows=rows)
    baseline = json.loads((HERE.parent/"tests/fixtures/m2_evaluation_dataset.json").read_text(encoding="utf8"))
    result = {"original":assess([(r,r.pop("expected")) for r in baseline], ignore_unlabeled=True),
              "extra":assess([(dict(zip(["title","description","error_logs","stack_trace"],r[:4])),dict(zip(keys,r[4:]))) for r in EXTRA])}
    rag = app.state.rag_service
    rag.model.encode(["warm up"])
    with TestClient(app) as client:
        def post(url, payload):
            res = client.post("/api/"+url, json=payload)
            assert res.status_code == 200, (url,res.status_code)
            return res.json()
        assert post("auth/register",dict(username="study_admin",email="study@example.local",
                                        password=secrets.token_urlsafe(24)))["user"]["role"] == "admin"
        result["demos"] = []
        timings = {}
        for case, expected in cases():
            created = post("bugs", case)
            stored = client.get("/api/bugs/"+created["bug_id"]).json()
            assert stored["source_code"] == case["source_code"] and stored["analysis_status"]=="completed"
            for _ in range(3):
                start = perf_counter()
                BugCreate(**case)
                timings.setdefault("validation",[]).append((perf_counter()-start)*1000)
                measured = app.state.agent_orchestrator.run(case,allowed_ids=[])
                for k,v in measured["agent_timings_ms"].items():
                    timings.setdefault(k,[]).append(v)
            root = stored["root_cause_analysis"]
            rem = stored["remediation"]
            causes = [h["hypothesis"].lower() for h in root["root_cause_hypotheses"]]
            checks = {k:fields(stored)[k] == expected[k] for k in keys[:4]}
            checks.update(top=bool(causes and expected["cause"] in causes[0]), any_cause=any(expected["cause"] in h for h in causes),
                          unexpected=sum(expected["cause"] not in h for h in causes),
                          action=expected["action"] in rem["recommendation_description"].lower(),
                          contract=case["expected_behavior"] in rem["implementation_guidance"],
                          validation=bool(rem["validation_steps"]),
                          duplicate=stored["duplicate_detection"]["duplicate_status"]==expected["duplicate"])
            result["demos"].append(dict(input=case,expected=expected,actual=stored,checks=checks))
        result["timings_ms"] = {k:dict(median=median(v),minimum=min(v),maximum=max(v),runs=len(v)) for k,v in timings.items()}
        item = result["demos"][0]["actual"]
        path = "bugs/"+item["bug_id"]
        fix = dict(confirmed_resolution="Validate the denominator before dividing and return HTTP 400 for zero days.",
                   confirmed_fix_details="Reject days equal to zero before computing the average.",
                   confirmed_root_cause="Missing denominator validation in the average function.")
        assert client.post("/api/"+path+"/knowledge-approve",json=fix).status_code==400
        post(path+"/resolve",fix)
        before = rag.get_stats()
        start = perf_counter()
        assert post(path+"/knowledge-approve",fix)["kb_indexed"]
        index_ms = (perf_counter()-start)*1000
        after = rag.get_stats()
        post(path+"/knowledge-approve",fix)
        assert after == rag.get_stats()
        query = "Report average divides by zero when no days are supplied"
        hits = rag.search_all_historical(query)["results"]
        assert hits[0]["bug_id"] == item["bug_id"]
        related = post("bugs", dict(result["demos"][0]["input"], title=query, description="Average crashes for a zero day interval."))
        assert item["bug_id"] in related["root_cause_analysis"]["historical_bug_ids"]
        result["growth"] = dict(before=before,after=after,index_ms=index_ms,repeat=rag.get_stats(),query=query,
                                hit=hits[0]["bug_id"],score=hits[0]["similarity_score"],followup=related["root_cause_analysis"],
                                remediation=related["remediation"])
        result["analytics"] = client.get("/api/analytics/defects?language=Python&component=API").json()
        assert result["analytics"]["total_bugs"] == 2 and result["analytics"]["confirmed_resolutions"]
        # Independent of the SQL demonstration. These authored histories are synthetic controls.
        from app.services.rag_service import HistoricalBugRAG
        history = HistoricalBugRAG(storage_path=Path.cwd() / "synthetic_controls")
        history.model = rag.model
        samples = list(cases())
        records = []
        for number, (case, label) in enumerate(samples):
            records.append(dict(bug_id=f"CONTROL-{number}", source="synthetic", component=case["component"],
                                summary=case["title"], description=label["known_cause"],
                                error_logs=case["error_logs"], exception_type=label["exception_type"],
                                root_cause=label["known_cause"], resolution=case["expected_behavior"]))
        history.import_records(records)
        controls = AgentOrchestrator(history)
        result["historical_controls"] = []
        for number, (case, label) in enumerate(samples):
            run = controls.run(case, allowed_ids=[])
            expected_id = records[number]["bug_id"]
            root = run["root_cause_analysis"]
            recs = run["remediation"]["recommendations"]
            result["historical_controls"].append(dict(expected=expected_id, root=root["historical_bug_ids"],
                rem=[bid for rec in recs if rec["evidence_type"] == "historical_evidence"
                     for bid in rec["supporting_historical_bugs"]],
                hypothesis=root["root_cause_hypotheses"][0]["hypothesis"],
                recommendation=recs[0]["implementation_guidance"], confidence=root["confidence_score"]))
        from benchmarks.remediation import evaluate as patch_study
        public = HistoricalBugRAG(storage_path=Path.cwd() / "patch_controls")
        public.model = rag.model
        result["public_patches"] = patch_study(pipe, public)
        result["insufficient"] = pipe.run({"description":"Unknown symptom."})["root_cause_analysis"]["status"]
        pairs = [
            ("Report API fails on zero days", "Report API fails on zero days", "duplicate"),
            ("Report API fails on zero days", "Report API fails for zero days", "duplicate"),
            ("Report API fails on zero days", "Report API fails due to a database timeout", "new"),
            ("Division by zero on report API", "Division by zero on invoice API", "related"),
            ("Timeout from exhausted database pool", "Database query timeout due to network", "related"),
            ("KeyError loading user profile", "KeyError loading user permissions", "related"),
            ("Profile object is null", "PDF export crashes on missing font", "new"),
            ("Login fails after password reset", "Password reset breaks login", "duplicate"),
        ]
        labels = {"Likely Duplicate":"duplicate","Related Issue":"related","New / No Significant Match":"new"}
        rows = []
        for a,b,label in pairs:
            v = rag.model.encode([a,b], normalize_embeddings=True)
            score = max(0,min(1,float(v[0] @ v[1])))
            pred = pipe.agents["duplicate_detection"].analyze({"title":a},[dict(bug_id="pair",title=b,similarity_score=score)])
            rows.append(dict(query=a,candidate=b,expected=label,predicted=labels[pred["duplicate_status"]],score=score))
        tp = sum(r["expected"]==r["predicted"]=="duplicate" for r in rows)
        positives = sum(r["expected"]=="duplicate" for r in rows)
        called = sum(r["predicted"]=="duplicate" for r in rows)
        result["pairs"] = dict(rows=rows,precision=tp/called if called else None,recall=tp/positives,
                               f1=2*tp/(called+positives),accuracy=sum(r["expected"]==r["predicted"] for r in rows)/len(rows))
    Path("verification.json").write_text(json.dumps(result,indent=2),encoding="utf8")


if __name__ == "__main__":
    if len(sys.argv) == 1:
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)/"backend"
            for name in ("app","tests","benchmarks"):
                shutil.copytree(HERE.parent/name,work/name,ignore=shutil.ignore_patterns("__pycache__"))
            subprocess.run([sys.executable,"-m","benchmarks.verify","isolated"],cwd=work,check=True,
                           env=dict(os.environ,STUDY_ROOT=str(work)))
            shutil.copy(work/"verification.json",HERE/"verification.json")
    else:
        assert Path(os.environ["STUDY_ROOT"]).resolve() == HERE.parent == Path.cwd()
        assert not Path("bug_database.db").exists() and not Path("vector_store").exists()
        evaluate()
