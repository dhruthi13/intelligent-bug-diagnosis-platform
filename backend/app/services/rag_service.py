from functools import cached_property
import json
import hashlib
import math
import re
from pathlib import Path
from typing import Any, Dict, Iterable, List

import chromadb
import pandas as pd
from sentence_transformers import SentenceTransformer


def _clean_text(value: Any, preserve_newlines: bool = False) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and math.isnan(value):
        return ""
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    text = str(value).replace("\x00", "").replace("\r\n", "\n").replace("\r", "\n")
    if text.strip().lower() in {"nan", "none", "null", "n/a"}:
        return ""
    if preserve_newlines:
        lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n")]
        return "\n".join(line for line in lines if line).strip()
    return re.sub(r"\s+", " ", text).strip()


class HistoricalBugRAG:
    SUBMITTED_COLLECTION_NAME = "submitted_bug_reports"
    CHUNK_SIZE = 800
    CHUNK_OVERLAP = 150

    def __init__(self, collection_name: str = "historical_bug_reports", *, storage_path=None) -> None:
        storage_path = storage_path or Path(__file__).resolve().parents[2] / "vector_store"
        storage_path.mkdir(parents=True, exist_ok=True)
        self.client = chromadb.PersistentClient(path=str(storage_path))
        self.collection = self._get_collection(collection_name)

    @cached_property
    def model(self):
        # Authentication and metadata requests do not require model downloads.
        try:
            return SentenceTransformer("all-MiniLM-L6-v2", local_files_only=True)
        except OSError:
            return SentenceTransformer("all-MiniLM-L6-v2")

    def _get_collection(self, collection_name: str) -> Any:
        return self.client.get_or_create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine"},
            embedding_function=None,
        )

    def clean_record(self, record: Dict[str, Any]) -> Dict[str, Any]:
        aliases = {
            "title": ("title", "summary", "bug_title", "issue_title"),
            "description": ("description", "details", "bug_description"),
            "bug_id": ("bug_id", "bugid", "issue_id", "id"),
            "resolution": ("resolution", "fix", "confirmed_resolution", "resolution_details"),
            "component": ("component", "affected_component", "module", "product"),
            "severity": ("severity", "bug_severity"),
            "priority": ("priority", "bug_priority"),
            "error_logs": ("error_logs", "error_log", "logs", "error_message"),
            "stack_trace": ("stack_trace", "trace", "stacktrace"),
            "comments": ("comments", "notes"),
            "source": ("source", "source_dataset", "dataset"),
        }
        cleaned: Dict[str, Any] = {}
        normalized_input: Dict[str, str] = {}
        multiline_keys = {"error_logs", "error_log", "logs", "stack_trace", "trace", "stacktrace", "patch", "diff", "patch_text"}
        for key, value in record.items():
            normalized_key = str(key).strip().lower().replace(" ", "_")
            if normalized_key in {"comments", "notes"} and isinstance(value, list):
                value = "\n".join(str(c.get("body") or c.get("text") or "") if isinstance(c, dict) else str(c)
                                  for c in value if c)
            normalized_input[normalized_key] = _clean_text(
                value,
                preserve_newlines=normalized_key in multiline_keys,
            )
        for canonical, names in aliases.items():
            value = ""
            for name in names:
                if normalized_input.get(name, ""):
                    value = normalized_input[name]
                    break
            cleaned[canonical] = value
        for key, value in normalized_input.items():
            if key not in cleaned or (not cleaned[key] and value):
                cleaned[key] = value

        cleaned["bug_id"] = cleaned.get("bug_id") or cleaned.get("id") or ""
        cleaned["summary"] = cleaned.get("summary") or cleaned.get("title") or ""
        cleaned["title"] = cleaned.get("title") or cleaned["summary"]
        cleaned["description"] = cleaned.get("description") or cleaned.get("details") or ""
        cleaned["resolution"] = cleaned.get("resolution") or cleaned.get("fix") or ""
        cleaned["comments"] = cleaned.get("comments") or ""
        cleaned["product"] = cleaned.get("product") or "unknown"
        cleaned["component"] = cleaned.get("component") or "unknown"
        cleaned["severity"] = (cleaned.get("severity") or "unknown").lower()
        cleaned["priority"] = (cleaned.get("priority") or "unknown").lower()
        cleaned["status"] = cleaned.get("status") or "unknown"
        cleaned["source"] = cleaned.get("source") or "unknown"
        cleaned["severity"] = {"blocker":"critical","major":"high","minor":"low","normal":"medium"}.get(
            cleaned["severity"], cleaned["severity"])
        cleaned["component"] = cleaned["component"].strip()
        cleaned["status"] = cleaned["status"].lower()
        cleaned["patch"] = cleaned.get("patch") or cleaned.get("diff") or cleaned.get("patch_text") or ""
        cleaned["resolution_status"] = cleaned.get("resolution_status") or cleaned.get("status") or "unknown"
        cleaned["resolution_status"] = cleaned["resolution_status"].lower()
        cleaned["root_cause"] = cleaned.get("root_cause") or cleaned.get("confirmed_root_cause") or ""
        cleaned["confirmed_fix_details"] = cleaned.get("confirmed_fix_details") or cleaned.get("fix_details") or ""
        return cleaned

    @staticmethod
    def is_usable_record(cleaned: Dict[str, Any]) -> bool:
        title = str(cleaned.get("summary") or cleaned.get("title") or "").strip()
        description = str(cleaned.get("description") or "").strip()
        logs = str(cleaned.get("error_logs") or "").strip()
        stack = str(cleaned.get("stack_trace") or "").strip()
        return any(len(val) >= 3 for val in (title, description, logs, stack))

    def chunk_text(
        self,
        text: str,
        chunk_size: int | None = None,
        overlap: int | None = None,
        min_chunk_length: int = 20,
    ) -> List[str]:
        chunk_size = chunk_size or self.CHUNK_SIZE
        overlap = overlap if overlap is not None else self.CHUNK_OVERLAP
        overlap = max(0, min(overlap, chunk_size - 1))
        text = " ".join(str(text or "").split())
        if not text:
            return []
        if len(text) <= chunk_size:
            return [text] if len(text) >= min_chunk_length else []
        chunks = []
        start = 0
        while start < len(text):
            end = min(len(text), start + chunk_size)
            chunk = text[start:end].strip()
            if len(chunk) >= (min_chunk_length if start == 0 else max(20, min_chunk_length)):
                chunks.append(chunk)
            if end >= len(text):
                break
            start = end - overlap
        return chunks

    def build_chunks(self, record: Dict[str, Any]) -> List[Dict[str, Any]]:
        fields = [
            ("summary", record.get("summary") or record.get("title") or "", 3),
            ("description", record.get("description") or "", 10),
            ("error_logs", record.get("error_logs") or "", 5),
            ("stack_trace", record.get("stack_trace") or "", 5),
            ("comments", record.get("comments") or "", 3),
            ("root_cause", record.get("root_cause") or "", 3),
            ("patch", record.get("patch") or "", 3),
            ("fix_details", record.get("confirmed_fix_details") or "", 3),
            ("resolution", record.get("resolution") or "", 3),
        ]
        chunks = []
        seen_documents = set()
        for chunk_type, text, min_len in fields:
            if chunk_type == "resolution" and str(text).strip().lower() in {"no resolution provided", "no resolution recorded"}:
                continue
            for chunk_index, chunk in enumerate(self.chunk_text(text, min_chunk_length=min_len)):
                normalized = chunk.lower()
                if normalized in seen_documents:
                    continue
                seen_documents.add(normalized)
                chunks.append({
                    "document": chunk,
                    "chunk_type": chunk_type,
                    "chunk_index": chunk_index,
                })
        return chunks

    def import_records(
        self,
        records: Iterable[Dict[str, Any]],
        collection_name: str | None = None,
        update_existing: bool = False,
    ) -> Dict[str, Any]:
        collection = self.collection if collection_name is None else self._get_collection(collection_name)
        cleaned_records = []
        seen_identifiers = set()
        skipped_records = 0
        failed_records = 0
        updated_records = 0
        failed_record_reasons = []
        for record in records:
            try:
                if not isinstance(record, dict):
                    failed_records += 1
                    failed_record_reasons.append("Record is not a JSON object.")
                    continue
                cleaned = self.clean_record(record)
                if not self.is_usable_record(cleaned):
                    failed_records += 1
                    failed_record_reasons.append("Missing usable title/summary, description, and logs.")
                    continue
                if not cleaned.get("summary"):
                    cleaned["summary"] = cleaned.get("description", "")[:120] or "No summary available"
                identifier = str(cleaned.get("bug_id") or "").strip()
                if not identifier or identifier == "UNKNOWN-1":
                    title = cleaned.get("summary") or cleaned.get("title") or ""
                    identifier = "IMPORT-" + hashlib.sha256(json.dumps(cleaned, sort_keys=True).encode()).hexdigest()[:20] if title else ""
                if not identifier:
                    failed_records += 1
                    failed_record_reasons.append("Missing usable bug ID and title.")
                    continue
                cleaned["bug_id"] = identifier
                if identifier in seen_identifiers:
                    skipped_records += 1
                    continue
                seen_identifiers.add(identifier)
                cleaned_records.append(cleaned)
            except Exception:
                failed_records += 1
                failed_record_reasons.append("Record could not be normalized.")

        existing = collection.get(include=["metadatas"])
        existing_ids_list = existing.get("ids") or []
        existing_metas = existing.get("metadatas") or []
        existing_chunk_ids = set(existing_ids_list)
        ids_by_bug: Dict[str, List[str]] = {}
        for idx, cid in enumerate(existing_ids_list):
            meta = existing_metas[idx] if idx < len(existing_metas) else {}
            bid = str(meta.get("bug_id") or "") if isinstance(meta, dict) else ""
            if bid:
                ids_by_bug.setdefault(bid, []).append(cid)
        if update_existing:
            to_delete = []
            for record in cleaned_records:
                bid = str(record.get("bug_id"))
                if bid in ids_by_bug:
                    to_delete.extend(ids_by_bug[bid])
                    updated_records += 1
            existing_chunk_ids -= set(to_delete)

        documents = []
        metadata = []
        ids = []
        imported_records = 0

        for record in cleaned_records:
            bug_id = str(record.get("bug_id"))
            if bug_id in ids_by_bug and not update_existing:
                skipped_records += 1
                continue
            chunks = self.build_chunks(record)
            if not chunks:
                skipped_records += 1
                continue
            record_added = False
            for chunk in chunks:
                chunk_id = f"{bug_id}::chunk-{chunk['chunk_type']}-{chunk['chunk_index']}"
                if chunk_id in existing_chunk_ids:
                    skipped_records += 1
                    continue
                documents.append(chunk["document"])
                ids.append(chunk_id)
                metadata.append({
                    "bug_id": bug_id,
                    "summary": record.get("summary") or record.get("title") or "Historical bug",
                    "product": record.get("product", "unknown"),
                    "component": record.get("component", "unknown"),
                    "severity": record.get("severity", "medium"),
                    "priority": record.get("priority", "medium"),
                    "status": record.get("status", "new"),
                    "resolution_status": record.get("resolution_status", "unknown"),
                    "confirmed_root_cause": record.get("root_cause", ""),
                    "confirmed_fix_details": record.get("confirmed_fix_details", ""),
                    "resolution": record.get("resolution", "No resolution provided"),
                    "source": record.get("source", "synthetic"),
                    "description": record.get("description") or "",
                    "error_logs": record.get("error_logs") or "",
                    "stack_trace": record.get("stack_trace") or "",
                    "exception_type": record.get("exception_type") or "",
                    "chunk_type": chunk["chunk_type"],
                    "chunk_index": str(chunk["chunk_index"]),
                    "original_record_reference": record.get("original_id") or bug_id,
                    "created_at": record.get("created_at", ""),
                    "modified_at": record.get("modified_at", ""),
                    "source_url": record.get("source_url", ""),
                })
                record_added = True
            if record_added:
                imported_records += 1

        if documents:
            embeddings = self.model.encode(documents, batch_size=32, convert_to_numpy=True)
            write = collection.upsert if update_existing else collection.add
            write(ids=ids, embeddings=embeddings.tolist(), documents=documents, metadatas=metadata)
            if update_existing:
                written = {item["bug_id"] for item in metadata}
                stale = {cid for bid in written for cid in ids_by_bug.get(bid, [])} - set(ids)
                if stale:
                    collection.delete(ids=list(stale))

        return {
            "message": "Historical dataset chunked and indexed successfully.",
            "imported_records": imported_records,
            "updated_records": updated_records,
            "indexed_chunks": len(documents),
            "skipped_records": skipped_records,
            "failed_records": failed_records,
            "failed_record_reasons": failed_record_reasons[:100],
            "source": "dataset",
        }

    def upsert_record(self, record: Dict[str, Any], collection_name: str | None = None) -> Dict[str, Any]:
        return self.import_records([record], collection_name=collection_name, update_existing=True)

    def get_record(self, bug_id: str, collection_name: str | None = None) -> Dict[str, Any] | None:
        collection = self.collection if collection_name is None else self._get_collection(collection_name)
        payload = collection.get(where={"bug_id": str(bug_id)}, include=["documents", "metadatas"])
        ids = payload.get("ids") or []
        if not ids:
            return None
        metadatas = payload.get("metadatas") or []
        first_meta = metadatas[0] if metadatas and isinstance(metadatas[0], dict) else {}
        return {
            "bug_id": str(bug_id),
            "chunk_ids": ids,
            "chunk_count": len(ids),
            "documents": payload.get("documents") or [],
            "metadata": first_meta,
        }

    def import_file(self, file_path: str, file_format: str) -> Dict[str, Any]:
        file_path_obj = Path(file_path)
        if file_format.lower() == "csv":
            try:
                df = pd.read_csv(file_path_obj)
                records = df.to_dict(orient="records")
            except Exception as exc:
                raise ValueError(f"The CSV file could not be parsed: {exc}") from exc
        elif file_format.lower() == "json":
            try:
                with open(file_path_obj, "r", encoding="utf-8") as handle:
                    payload = json.load(handle)
            except json.JSONDecodeError as exc:
                raise ValueError(f"The JSON file is malformed: {exc}") from exc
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

    def historical_stats(self):
        targets = {self.collection.name, "mozilla_bug_reports", "apache_bug_reports", "eclipse_bug_reports"}
        ids = set()
        chunks = 0
        for col in self.client.list_collections():
            if col.name in targets:
                rows = col.get(include=["metadatas"])["metadatas"]
                ids.update(m["bug_id"] for m in rows if m and m.get("bug_id"))
                chunks += len(rows)
        return {"record_count": len(ids), "chunk_count": chunks, "collection_name": "All historical collections"}

    def get_stats(self, collection_name: str | None = None) -> Dict[str, Any]:
        collection = self.collection if collection_name is None else self._get_collection(collection_name)
        payload = collection.get(include=["metadatas"])
        metadatas = payload.get("metadatas") or []
        unique_ids = {
            str(metadata.get("bug_id"))
            for metadata in metadatas
            if isinstance(metadata, dict) and metadata.get("bug_id")
        }
        return {"collection_name": collection.name, "record_count": len(unique_ids), "chunk_count": collection.count()}

    def list_records(
        self,
        query: str = "",
        component: str = "",
        source: str = "",
        limit: int = 50,
        offset: int = 0,
        collection_names: Iterable[str] | None = None,
    ) -> Dict[str, Any]:
        targets = list(collection_names or (
            self.collection.name,
            "mozilla_bug_reports",
            "apache_bug_reports",
            "eclipse_bug_reports",
        ))
        existing_names = {col.name for col in self.client.list_collections()}
        records_by_id: Dict[str, Dict[str, Any]] = {}
        for name in targets:
            if name not in existing_names:
                continue
            col = self._get_collection(name)
            payload = col.get(include=["metadatas"])
            for meta in payload.get("metadatas") or []:
                if not isinstance(meta, dict):
                    continue
                bid = str(meta.get("bug_id") or "").strip()
                if not bid:
                    continue
                entry = records_by_id.setdefault(bid, {
                    "bug_id": bid,
                    "title": str(meta.get("summary") or "Historical bug"),
                    "description": str(meta.get("description") or ""),
                    "component": str(meta.get("component") or "unknown"),
                    "product": str(meta.get("product") or "unknown"),
                    "severity": str(meta.get("severity") or "medium"),
                    "priority": str(meta.get("priority") or "medium"),
                    "status": str(meta.get("status") or "resolved"),
                    "resolution": str(meta.get("resolution") or ""),
                    "confirmed_root_cause": str(meta.get("confirmed_root_cause") or ""),
                    "source": str(meta.get("source") or name),
                    "source_url": str(meta.get("source_url") or ""),
                    "collection": name,
                    "chunk_count": 0,
                })
                entry["chunk_count"] += 1

        q_lower = query.strip().lower()
        comp_lower = component.strip().lower()
        src_lower = source.strip().lower()
        filtered = []
        for item in records_by_id.values():
            if comp_lower and comp_lower not in item["component"].lower():
                continue
            if src_lower and src_lower not in item["source"].lower():
                continue
            if q_lower:
                haystack = f"{item['bug_id']} {item['title']} {item['description']} {item['resolution']} {item['confirmed_root_cause']} {item['component']}".lower()
                if q_lower not in haystack:
                    continue
            filtered.append(item)

        filtered.sort(key=lambda item: item["bug_id"])
        total = len(filtered)
        page = filtered[offset:offset + limit]
        return {"total": total, "limit": limit, "offset": offset, "records": page}

    def reindex_records(
        self,
        records: Iterable[Dict[str, Any]],
        collection_name: str | None = None,
    ) -> Dict[str, Any]:
        collection = self.collection if collection_name is None else self._get_collection(collection_name)
        records = list(records)
        # Never remove the only copy of a legacy unchunked record on a failed import.
        before = set(collection.get(include=[])["ids"])
        result = self.import_records(records, collection_name=collection.name, update_existing=True)
        after = set(collection.get(include=[])["ids"])
        result["migrated_legacy_records"] = sum("::chunk-" not in key for key in before - after)
        return result

    def backup_collection(self, collection_name: str | None = None) -> Dict[str, Any]:
        collection = self.collection if collection_name is None else self._get_collection(collection_name)
        payload = collection.get(include=["documents", "metadatas", "embeddings"])
        embeddings = payload.get("embeddings")
        serializable_embeddings = embeddings.tolist() if hasattr(embeddings, "tolist") else embeddings
        backup = {
            "collection_name": collection.name,
            "ids": payload.get("ids", []),
            "documents": payload.get("documents", []),
            "metadatas": payload.get("metadatas", []),
            "embeddings": serializable_embeddings,
        }
        backup_dir = Path(__file__).resolve().parents[2] / "backups"
        backup_dir.mkdir(parents=True, exist_ok=True)
        from datetime import datetime, timezone
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        backup_path = backup_dir / f"{collection.name}_{timestamp}.json"
        backup_path.write_text(json.dumps(backup, ensure_ascii=False), encoding="utf-8")
        return {
            "collection_name": collection.name,
            "record_count": len(set(
                str(metadata.get("bug_id"))
                for metadata in (payload.get("metadatas") or [])
                if isinstance(metadata, dict) and metadata.get("bug_id")
            )),
            "chunk_count": len(payload.get("ids") or []),
            "backup_path": str(backup_path),
        }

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
                "owner_id": str(report.get("owner_id") or ""),
                "source": "submitted",
                "summary": str(report.get("title") or ""),
                "description": str(report.get("description") or ""),
                "component": str(report.get("component") or "unknown"),
                "resolution": "",
            }],
        )

    def search_submitted_bugs(self, query: str, limit: int = 5, allowed_ids=None) -> Dict[str, Any]:
        if allowed_ids is not None and not allowed_ids:
            return {"results": []}
        where = {"bug_id": {"$in": list(allowed_ids)}} if allowed_ids is not None else None
        return self.search(query, limit=limit, collection_name=self.SUBMITTED_COLLECTION_NAME, where=where)

    def search_all_historical(
        self,
        query: str,
        limit: int = 5,
        collection_names: Iterable[str] | None = None,
    ) -> Dict[str, Any]:
        targets = list(collection_names or (
            self.collection.name,
            "mozilla_bug_reports",
            "apache_bug_reports",
            "eclipse_bug_reports",
        ))
        existing_names = {col.name for col in self.client.list_collections()}
        merged: Dict[str, Dict[str, Any]] = {}
        vector = self.model.encode([query], convert_to_numpy=True)
        for name in targets:
            if name not in existing_names:
                continue
            res = self.search(query, limit=limit, collection_name=name, vector=vector)
            for item in res.get("results", []):
                bid = str(item.get("bug_id") or "")
                if not bid:
                    continue
                if bid not in merged or float(item.get("similarity_score", 0)) > float(merged[bid].get("similarity_score", 0)):
                    merged[bid] = item
        ranked = sorted(merged.values(), key=lambda x: float(x.get("similarity_score", 0)), reverse=True)[:limit]
        return {
            "message": f"Found {len(ranked)} relevant historical bug records." if ranked else "No historical data has been indexed yet.",
            "results": ranked,
        }

    def search(
        self,
        query: str,
        limit: int = 5,
        collection_name: str | None = None,
        where=None, vector=None,
    ) -> Dict[str, Any]:
        collection = self.collection if collection_name is None else self._get_collection(collection_name)
        count = collection.count()
        if count == 0:
            return {
                "message": "No historical data has been indexed yet. Import a CSV or JSON dataset first.",
                "results": [],
            }

        embedding = vector if vector is not None else self.model.encode([query], convert_to_numpy=True)
        n_results = min(max(limit * 3, limit), count)
        results = collection.query(
            query_embeddings=embedding.tolist(),
            n_results=n_results,
            **({"where": where} if where else {}),
            include=["documents", "metadatas", "distances"],
        )

        final_results = []
        seen_bug_ids = set()
        for index, document in enumerate(results.get("documents", [[]])[0]):
            metadata = results.get("metadatas", [[]])[0][index]
            distance = results.get("distances", [[]])[0][index]
            score = max(0.0, round(1 - float(distance), 4))
            if not isinstance(metadata, dict) or not metadata.get("bug_id"):
                continue
            bug_id = metadata["bug_id"]
            if bug_id in seen_bug_ids:
                continue
            seen_bug_ids.add(bug_id)
            final_results.append(
                {
                    "bug_id": bug_id,
                    "title": metadata.get("summary", "Historical bug"),
                    "description": metadata.get("description") or document[:400],
                    "resolution": metadata.get("resolution", "No resolution recorded"),
                    "similarity_score": score,
                    "metadata": metadata,
                }
            )
            if len(final_results) >= limit:
                break

        return {"message": f"Found {len(final_results)} relevant historical bug records.", "results": final_results}
