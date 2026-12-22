"""Patch-derived regression probes. Only the report goes into the blind run."""
import json
from pathlib import Path

HERE = Path(__file__).parent
# Report, contract, historical cause, historical fix, and reviewed rubric.
CASES = {
    "InterleaveEvenlyTests.test_no_iterables": (
        "IndexError in interleave_evenly with no iterables",
        "An empty collection of inputs should yield nothing with or without explicit lengths.",
        "Empty dimensions are indexed before checking sequence bounds.",
        "Exit the generator before sorting and indexing when there are no dimensions.",
        "bounds", ("before indexing", "empty sequence"), "indices"),
    "BucketTests.test_falsey_validator_is_honoured": (
        "bucket ignores a falsy callable validator and accepts forbidden items",
        "A supplied validator must control membership even when it evaluates to false.",
        "The truthiness fallback silently replaces a falsey callable.",
        "Use an explicit None check to select the default validator.",
        "truthiness", ("only when", "none", "invoke"), "rejects"),
    "BucketTests.test_in_does_not_add_key": (
        "A failed membership check creates a phantom key in bucket",
        "Only keys observed in the input should be listed after a miss.",
        "A defaultdict lookup inserts a key during a read.",
        "Read via get and create cache entries only on observed items.",
        "initializing", ("non-mutating", "get", "real items"), "unchanged"),
    "ChunkedEvenTests.test_zero_chunk_size": (
        "chunked_even consumes input then raises ValueError for a zero chunk size",
        "Yield nothing at zero without advancing the input.",
        "Zero chunk size reaches slicing after input has been consumed.",
        "Guard n before reading the source and stop iteration at zero.",
        "consumption", ("before consuming", "return", "zero"), "untouched"),
}


SUMMARIES = {
    "InterleaveEvenlyTests.test_no_iterables": "Empty iterable list raises IndexError when interleaving evenly",
    "BucketTests.test_falsey_validator_is_honoured": "Falsey bucket validator callable silently replaced",
    "BucketTests.test_in_does_not_add_key": "Missing bucket lookup adds a key to the mapping",
    "ChunkedEvenTests.test_zero_chunk_size": "Zero chunk size loses input elements in chunked_even",
}


def evaluate(pipe, history):
    from app.agents.agent_orchestrator import AgentOrchestrator
    from benchmarks.patch_replay import TESTS, REPO

    patches = json.loads((HERE / "patches.json").read_text())
    assert {p["test"]: p["patch"] for p in patches} == {v: REPO + "/commit/" + k for k, v in TESTS.items()}
    reports, records = {}, []
    for patch in patches:
        assert patch["before"] != "PASS" and patch["after"] == "PASS"
        name = patch["test"]
        title, contract, cause, fix, *_ = CASES[name]
        reports[name] = dict(title=title, description=title, expected_behavior=contract, component="Iterators")
        records.append(dict(bug_id="MI-" + patch["patch"].split("/")[-1][:8], source="github",
                            source_url=patch["patch"], component="Iterators", summary=SUMMARIES[name],
                            description=cause, root_cause=cause, resolution=fix))
    blind = {name: pipe.run(report, allowed_ids=[]) for name, report in reports.items()}
    history.import_records(records)
    grounded = AgentOrchestrator(history)
    rows = []
    for name, record in zip(reports, records):
        report = reports[name]
        assisted = grounded.run(report, allowed_ids=[])
        assert not blind[name]["agent_failures"] and not assisted["agent_failures"]
        _, contract, _, fix, cause, terms, validation = CASES[name]
        root = blind[name]["root_cause_analysis"]
        action = blind[name]["remediation"]["recommendations"][0]
        recs = assisted["remediation"]["recommendations"]
        citations = [r for r in recs if r["evidence_type"] == "historical_evidence"]
        ids = {i for rec in citations for i in rec["supporting_historical_bugs"]}
        checks = dict(
            technical=all(t in action["recommendation_description"].lower() for t in terms),
            causal=cause in root["root_cause_hypotheses"][0]["hypothesis"].lower(),
            relevant=action["recommendation_description"] == recs[0]["recommendation_description"]
                     and all(t in recs[0]["implementation_guidance"].lower().split("preserve the reported")[0]
                             for t in terms),
            evidence=ids == {record["bug_id"]} and any(fix in r["recommendation_description"] for r in citations),
            contract=contract in action["implementation_guidance"],
            actionable=validation in " ".join(action["validation_steps"]).lower(),
        )
        unsupported = [r for r in recs if not (
            (r["evidence_type"] == "historical_evidence"
             and r["supporting_historical_bugs"] == [record["bug_id"]]
             and (fix in r["recommendation_description"] or "Cross-check" in r["recommendation_description"]))
            or (r["evidence_type"] == "agent_generated_reasoning"
                and all(t in r["recommendation_description"].lower() for t in terms))
        )]
        rows.append(dict(unsupported_count=len(unsupported), test=name, patch=record["source_url"], report=report, checks=checks,
                         hypothesis=root["root_cause_hypotheses"][0], blind=action, assisted=recs))
    return rows
