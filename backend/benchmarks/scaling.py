"""Run offline with python -m benchmarks.scaling from backend after indexing."""
from collections import defaultdict
from pathlib import Path
from statistics import mean, median
from tempfile import mkdtemp
from time import perf_counter
import json
import shutil

from app.agents.agent_orchestrator import AgentOrchestrator
from app.services.rag_service import HistoricalBugRAG

PROBES = {
    "GH-MOZILLA-22748": "Trailing whitespace in PDF search makes the wrong text highlighted",
    "GH-ECLIPSE-5888": "Java compiler null pointer in TypePattern isUnconditional",
    "GH-APACHE-56040": "Windows 2022 CI jobs fail because unzip is unavailable",
}


def run():
    root = Path(mkdtemp(prefix="diagnosis-scale-"))
    shutil.copytree(Path(__file__).resolve().parents[1] / "vector_store", root / "snapshot")
    source = HistoricalBugRAG(storage_path=root / "snapshot")
    public = HistoricalBugRAG(storage_path=root / "isolated")
    source.model = public.model
    public.model.encode(["warm up"])
    groups = defaultdict(list)
    titles = {}
    for name in ["mozilla", "eclipse", "apache"]:
        payload = source._get_collection(name + "_bug_reports").get(include=["documents","embeddings","metadatas"])
        for i, meta in enumerate(payload["metadatas"]):
            if not meta.get("source", "").startswith("github_"):
                continue
            bid = meta["bug_id"]
            titles[bid] = meta["summary"]
            groups[bid].append((payload["ids"][i], payload["documents"][i], payload["embeddings"][i].tolist(), meta))
    assert all(groups[key] for key in PROBES), "Refresh probe labels for the new dataset snapshot"
    ordered = list(PROBES) + sorted(set(groups) - PROBES.keys())
    output = []
    offset = 0
    for size in [26,100,500,1000]:
        if size > len(groups):
            continue
        rows = [row for bid in ordered[offset:size] for row in groups[bid]]
        ids, docs, vectors, metadata = map(list, zip(*rows))
        start = perf_counter()
        public.collection.add(ids=ids, documents=docs, embeddings=vectors, metadatas=metadata)
        elapsed = perf_counter() - start
        offset = size
        pipeline = AgentOrchestrator(public)
        times, runs, ranks, exact, predictions, scores = [], [], [], [], [], []
        for bid, query in PROBES.items():
            exact.append(public.search(titles[bid], limit=1)["results"][0]["bug_id"] == bid)
            for _ in range(3):
                start = perf_counter()
                hits = public.search(query, limit=5)["results"]
                times.append((perf_counter() - start) * 1000)
                result = pipeline.run({"title": query, "description": query}, allowed_ids=[])
                assert not result["agent_failures"], result["agent_failures"]
                runs.append(result["agent_timings_ms"]["total_ms"])
            rank = next((n for n,h in enumerate(hits,1) if h["bug_id"] == bid), None)
            ranks.append(rank)
            assert all(h["metadata"]["source_url"].startswith("https://github.com/") for h in hits)
            scores.append([h["similarity_score"] for h in hits])
            dup = result["duplicate_detection"]
            predictions.append(dup["is_duplicate"] and dup["matching_bugs"][0]["bug_id"] == bid)
        output.append(dict(records=size, chunks=public.collection.count(), incremental_index_s=round(elapsed,3),
                           lookup_ms=round(median(times),2), lookup_range=[min(times), max(times)],
                           diagnosis_ms=round(median(runs),2), diagnosis_range=[min(runs),max(runs)],
                           exact_top1=sum(exact), ranks=ranks, scores=scores, duplicate_hits=sum(predictions),
                           recall5=sum(bool(r) for r in ranks)/len(ranks),
                           mrr=mean(1/r if r else 0 for r in ranks)))
        print(output[-1], flush=True)
    Path("benchmarks/scaling.json").write_text(json.dumps(output, indent=2))


if __name__ == "__main__":
    run()
