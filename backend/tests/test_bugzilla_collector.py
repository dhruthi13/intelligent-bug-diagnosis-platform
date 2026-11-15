import json
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlparse

import chromadb
import numpy as np

from app.services.bugzilla_collector import (
    MOZILLA_COLLECTION_NAME,
    BugzillaAPIError,
    MozillaBugzillaCollector,
)
from app.services.rag_service import HistoricalBugRAG


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def read(self):
        return json.dumps(self.payload).encode("utf-8")


class FakeRAGService:
    def __init__(self):
        self.ids_by_collection = {}
        self.records_by_collection = {}

    def import_records(self, records, collection_name=None):
        assert collection_name == MOZILLA_COLLECTION_NAME
        existing_ids = self.ids_by_collection.setdefault(collection_name, set())
        new_records = [record for record in records if record["bug_id"] not in existing_ids]
        existing_ids.update(record["bug_id"] for record in new_records)
        self.records_by_collection[collection_name] = records
        return {"imported_records": len(new_records)}


def _bug(bug_id, summary):
    return {
        "id": bug_id,
        "summary": summary,
        "status": "RESOLVED",
        "resolution": "FIXED",
        "creation_time": "2001-01-01T00:00:00Z",
        "last_change_time": "2001-02-01T00:00:00Z",
        "product": "Firefox",
        "component": "General",
        "priority": "P2",
        "severity": "normal",
    }


def _comments(bug_id, text):
    return {"bugs": {str(bug_id): {"comments": [{"text": text}]}}}


def test_fetch_paginates_normalizes_and_deduplicates_indexing(tmp_path):
    requested_offsets = []

    def opener(request, timeout):
        parsed = urlparse(request.full_url)
        if parsed.path.endswith("/bug"):
            query = parse_qs(parsed.query)
            offset = int(query["offset"][0])
            requested_offsets.append(offset)
            if offset == 0:
                return FakeResponse({"bugs": [_bug(101, "First Firefox report"), _bug(102, "Second Firefox report")]})
            return FakeResponse({"bugs": [_bug(103, "Third Firefox report")]})

        bug_id = int(parsed.path.split("/")[-2])
        return FakeResponse(_comments(bug_id, f"Original description for {bug_id}"))

    collector = MozillaBugzillaCollector(
        data_dir=tmp_path,
        opener=opener,
        request_interval_seconds=0,
        max_retries=0,
        sleep=lambda _: None,
    )
    rag = FakeRAGService()

    first = collector.collect_and_index(rag, batch_size=3, page_size=2)
    second = collector.collect_and_index(rag, batch_size=3, page_size=2)

    assert first["fetched_records"] == 3
    assert first["normalized_records"] == 3
    assert first["indexed_records"] == 3
    assert first["bug_ids"] == ["MOZ-101", "MOZ-102", "MOZ-103"]
    assert first["source_urls"][0] == "https://bugzilla.mozilla.org/show_bug.cgi?id=101"
    assert requested_offsets == [0, 2, 0, 2]
    assert second["indexed_records"] == 0
    assert first["raw_file"] != first["normalized_file"]
    assert (tmp_path / "raw").is_dir()
    assert (tmp_path / "normalized").is_dir()
    normalized = json.loads(Path(first["normalized_file"]).read_text(encoding="utf-8"))
    assert normalized[0]["description"] == "Original description for 101"
    assert normalized[0]["created_at"] == "2001-01-01T00:00:00Z"
    assert normalized[0]["modified_at"] == "2001-02-01T00:00:00Z"
    assert normalized[0]["source"] == "mozilla_bugzilla"


def test_missing_fields_are_normalized_and_missing_ids_are_skipped(tmp_path):
    def opener(request, timeout):
        parsed = urlparse(request.full_url)
        if parsed.path.endswith("/bug"):
            return FakeResponse({"bugs": [{"id": None}, {"id": 404}]})
        return FakeResponse({"bugs": {"404": {"comments": []}}})

    collector = MozillaBugzillaCollector(
        data_dir=tmp_path,
        opener=opener,
        request_interval_seconds=0,
        max_retries=0,
        sleep=lambda _: None,
    )

    result = collector.fetch(batch_size=2)

    assert result["fetched_records"] == 2
    assert len(result["normalized_records"]) == 1
    assert result["normalized_records"][0] == {
        "bug_id": "MOZ-404",
        "summary": "No summary available",
        "description": "",
        "status": "UNKNOWN",
        "resolution": "",
        "created_at": "",
        "modified_at": "",
        "product": "unknown",
        "component": "unknown",
        "priority": "unknown",
        "severity": "unknown",
        "source": "mozilla_bugzilla",
        "source_url": "https://bugzilla.mozilla.org/show_bug.cgi?id=404",
    }
    assert len(result["warnings"]) == 1


def test_rate_limit_retries_with_retry_after(tmp_path):
    calls = 0

    def opener(request, timeout):
        nonlocal calls
        calls += 1
        if calls == 1:
            raise HTTPError(request.full_url, 429, "Rate limited", {"Retry-After": "0"}, None)
        return FakeResponse({"bugs": []})

    collector = MozillaBugzillaCollector(
        data_dir=tmp_path,
        opener=opener,
        request_interval_seconds=0,
        max_retries=1,
        sleep=lambda _: None,
    )

    result = collector.fetch(batch_size=1)

    assert result["fetched_records"] == 0
    assert calls == 2


def test_network_failure_retries_then_reports_error(tmp_path):
    calls = 0

    def opener(request, timeout):
        nonlocal calls
        calls += 1
        raise URLError("connection unavailable")

    collector = MozillaBugzillaCollector(
        data_dir=tmp_path,
        opener=opener,
        request_interval_seconds=0,
        max_retries=1,
        sleep=lambda _: None,
    )

    try:
        collector.fetch(batch_size=1)
    except BugzillaAPIError as exc:
        assert "Unable to reach Bugzilla" in str(exc)
    else:
        raise AssertionError("A failed network request must not be reported as a successful collection.")
    assert calls == 2


class FakeEmbeddingModel:
    def encode(self, texts, batch_size=32, convert_to_numpy=True):
        return np.ones((len(texts), 3), dtype=np.float32)


def test_mozilla_collection_is_separate_and_duplicate_imports_are_skipped(tmp_path):
    rag = HistoricalBugRAG.__new__(HistoricalBugRAG)
    rag.client = chromadb.PersistentClient(path=str(tmp_path / "vector_store"))
    rag.model = FakeEmbeddingModel()
    rag.collection = rag.client.get_or_create_collection(
        name="historical_bug_reports",
        metadata={"hnsw:space": "cosine"},
        embedding_function=None,
    )
    synthetic = {
        "bug_id": "MOZ-1001",
        "summary": "Synthetic demonstration",
        "description": "A synthetic example record.",
        "source": "synthetic",
    }
    mozilla = {
        "bug_id": "MOZ-1001",
        "summary": "Actual Mozilla report",
        "description": "Original Mozilla description.",
        "source": "mozilla_bugzilla",
        "source_url": "https://bugzilla.mozilla.org/show_bug.cgi?id=1001",
        "created_at": "2001-01-01T00:00:00Z",
        "modified_at": "2001-02-01T00:00:00Z",
    }

    assert rag.import_records([synthetic])["imported_records"] == 1
    assert rag.import_records([mozilla], collection_name=MOZILLA_COLLECTION_NAME)["imported_records"] == 1
    assert rag.import_records([mozilla], collection_name=MOZILLA_COLLECTION_NAME)["imported_records"] == 0
    assert rag.get_stats()["record_count"] == 1
    assert rag.get_stats(collection_name=MOZILLA_COLLECTION_NAME)["record_count"] == 1
    metadata = rag._get_collection(MOZILLA_COLLECTION_NAME).get(include=["metadatas"])["metadatas"][0]
    assert metadata["source"] == "mozilla_bugzilla"
    assert metadata["source_url"] == mozilla["source_url"]
    assert metadata["created_at"] == mozilla["created_at"]
    search = rag.search("original Mozilla description", collection_name=MOZILLA_COLLECTION_NAME)
    assert search["results"][0]["bug_id"] == "MOZ-1001"
    assert search["results"][0]["description"] == mozilla["description"]
