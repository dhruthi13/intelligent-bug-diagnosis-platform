import json
from pathlib import Path
from typing import Any, Dict, Iterable, List

import chromadb
import pandas as pd
from sentence_transformers import SentenceTransformer


class HistoricalBugRAG:
    SUBMITTED_COLLECTION_NAME = "submitted_bug_reports"

    def __init__(self, collection_name: str = "historical_bug_reports") -> None:
        self.model = SentenceTransformer("all-MiniLM-L6-v2")
        storage_path = Path(__file__).resolve().parents[2] / "vector_store"
        storage_path.mkdir(parents=True, exist_ok=True)
        self.client = chromadb.PersistentClient(path=str(storage_path))
        self.collection = self._get_collection(collection_name)

    def _get_collection(self, collection_name: str) -> Any:
        return self.client.get_or_create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine"},
            embedding_function=None,
        )

    def clean_record(self, record: Dict[str, Any]) -> Dict[str, Any]:
        cleaned: Dict[str, Any] = {}
        for key, value in record.items():
            normalized_key = str(key).strip().lower().replace(" ", "_")
            if value is None or value == "":
                cleaned[normalized_key] = ""
            else:
                cleaned[normalized_key] = str(value).strip()

        cleaned.setdefault("bug_id", cleaned.get("bug_id") or cleaned.get("id") or "UNKNOWN-1")
        cleaned.setdefault("summary", cleaned.get("summary") or cleaned.get("title") or "No summary available")
        cleaned.setdefault("description", cleaned.get("description") or cleaned.get("details") or "No description available")
        cleaned.setdefault("resolution", cleaned.get("resolution") or cleaned.get("fix") or "No resolution provided")
        cleaned.setdefault("comments", cleaned.get("comments") or "")
        cleaned.setdefault("product", cleaned.get("product") or "unknown")
        cleaned.setdefault("component", cleaned.get("component") or "unknown")
        cleaned.setdefault("severity", cleaned.get("severity") or "medium")
        cleaned.setdefault("priority", cleaned.get("priority") or "medium")
        cleaned.setdefault("status", cleaned.get("status") or "new")
        cleaned.setdefault("source", cleaned.get("source") or "synthetic")
        return cleaned

    def import_records(
        self,
        records: Iterable[Dict[str, Any]],
        collection_name: str | None = None,
    ) -> Dict[str, Any]:
        collection = self.collection if collection_name is None else self._get_collection(collection_name)
        existing_ids = set(collection.get(include=[]).get("ids", []))
        cleaned_records = []
        seen_identifiers = set()
        for record in records:
            cleaned = self.clean_record(record)
            identifier = str(cleaned.get("bug_id", cleaned.get("summary", "unknown"))).strip()
            if not identifier or identifier in seen_identifiers or identifier in existing_ids:
                continue
            seen_identifiers.add(identifier)
            cleaned_records.append(cleaned)

        if not cleaned_records:
            return {
                "message": "No valid new records were supplied for import.",
                "imported_records": 0,
                "source": "dataset",
            }

        documents = []
        metadata = []
        ids = []

        for index, record in enumerate(cleaned_records):
            summary = record.get("summary", "")
            description = record.get("description", "")
            comments = record.get("comments", "")
            resolution = record.get("resolution", "")
            logs = record.get("error_logs") or record.get("stack_trace") or ""
            combined_text = "\n".join(
                part for part in [summary, description, logs, comments, resolution] if part and str(part).strip()
            )
            bug_id = str(record.get("bug_id") or f"synthetic-{index}")
            documents.append(combined_text)
            metadata.append(
                {
                    "bug_id": bug_id,
                    "summary": summary,
                    "product": record.get("product", "unknown"),
                    "component": record.get("component", "unknown"),
                    "severity": record.get("severity", "medium"),
                    "priority": record.get("priority", "medium"),
                    "status": record.get("status", "new"),
                    "resolution": resolution,
                    "source": record.get("source", "synthetic"),
                    "description": record.get("description", ""),
                    "created_at": record.get("created_at", ""),
                    "modified_at": record.get("modified_at", ""),
                    "source_url": record.get("source_url", ""),
                }
            )
            ids.append(bug_id)

        embeddings = self.model.encode(documents, batch_size=32, convert_to_numpy=True)
        collection.add(ids=ids, embeddings=embeddings.tolist(), documents=documents, metadatas=metadata)
        return {"message": "Historical dataset imported successfully.", "imported_records": len(cleaned_records), "source": "dataset"}

    def import_file(self, file_path: str, file_format: str) -> Dict[str, Any]:
        file_path_obj = Path(file_path)
        if file_format.lower() == "csv":
            df = pd.read_csv(file_path_obj)
            records = df.to_dict(orient="records")
        elif file_format.lower() == "json":
            with open(file_path_obj, "r", encoding="utf-8") as handle:
                payload = json.load(handle)
            if isinstance(payload, list):
                records = payload
            elif isinstance(payload, dict):
                records = payload.get("bugs", payload.get("records", []))
            else:
                records = []
        else:
            raise ValueError(f"Unsupported dataset format: {file_format}")

        if not records:
            return {"message": "The file was parsed but no records were available for indexing.", "imported_records": 0, "source": file_format.upper()}

        return self.import_records(records)

    def get_stats(self, collection_name: str | None = None) -> Dict[str, Any]:
        collection = self.collection if collection_name is None else self._get_collection(collection_name)
        count = collection.count()
        return {"collection_name": collection.name, "record_count": count}

    def index_submitted_bug(self, report: Dict[str, Any]) -> None:
        collection = self._get_collection(self.SUBMITTED_COLLECTION_NAME)
        existing = set(collection.get(include=[]).get("ids", []))
        bug_id = str(report.get("bug_id") or "")
        if not bug_id or bug_id in existing:
            return
        document = "\n".join(
            str(report.get(field) or "")
            for field in ["title", "description", "error_logs", "stack_trace"]
            if report.get(field)
        )
        embedding = self.model.encode([document], convert_to_numpy=True)
        collection.add(
            ids=[bug_id],
            embeddings=embedding.tolist(),
            documents=[document],
            metadatas=[{
                "bug_id": bug_id,
                "summary": str(report.get("title") or ""),
                "description": str(report.get("description") or ""),
                "component": str(report.get("component") or "unknown"),
                "resolution": "",
            }],
        )

    def search_submitted_bugs(self, query: str, limit: int = 5) -> Dict[str, Any]:
        return self.search(query, limit=limit, collection_name=self.SUBMITTED_COLLECTION_NAME)

    def search(
        self,
        query: str,
        limit: int = 5,
        collection_name: str | None = None,
    ) -> Dict[str, Any]:
        collection = self.collection if collection_name is None else self._get_collection(collection_name)
        count = collection.count()
        if count == 0:
            return {
                "message": "No historical data has been indexed yet. Import a CSV or JSON dataset first.",
                "results": [],
            }

        embedding = self.model.encode([query], convert_to_numpy=True)
        results = collection.query(
            query_embeddings=embedding.tolist(),
            n_results=limit,
            include=["documents", "metadatas", "distances"],
        )

        final_results = []
        for index, document in enumerate(results.get("documents", [[]])[0]):
            metadata = results.get("metadatas", [[]])[0][index]
            distance = results.get("distances", [[]])[0][index]
            score = max(0.0, round(1 - float(distance), 4))
            final_results.append(
                {
                    "bug_id": metadata.get("bug_id", "unknown"),
                    "title": metadata.get("summary", "Historical bug"),
                    "description": metadata.get("description") or document[:400],
                    "resolution": metadata.get("resolution", "No resolution recorded"),
                    "similarity_score": score,
                    "metadata": metadata,
                }
            )

        return {"message": f"Found {len(final_results)} relevant historical bug records.", "results": final_results}
