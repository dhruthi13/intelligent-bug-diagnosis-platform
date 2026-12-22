import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlencode
from urllib.request import urlopen
from uuid import uuid4

from app.services.bugzilla_collector import BugzillaAPIError, MozillaBugzillaCollector


ECLIPSE_API_BASE = "https://bugs.eclipse.org/bugs/rest"
ECLIPSE_SOURCE_URL = "https://bugs.eclipse.org/bugs/show_bug.cgi?id={bug_id}"
ECLIPSE_COLLECTION_NAME = "eclipse_bug_reports"

APACHE_JIRA_API_BASE = "https://issues.apache.org/jira/rest/api/2"
APACHE_JIRA_SOURCE_URL = "https://issues.apache.org/jira/browse/{issue_key}"
APACHE_COLLECTION_NAME = "apache_bug_reports"


class EclipseBugzillaCollector(MozillaBugzillaCollector):
    """Collects and normalizes public defect reports from Eclipse Bugzilla REST API."""

    def __init__(self, data_dir: Path | None = None, api_base_url: str = ECLIPSE_API_BASE, **kwargs: Any) -> None:
        resolved_dir = data_dir or Path(__file__).resolve().parents[3] / "data" / "eclipse"
        super().__init__(data_dir=resolved_dir, api_base_url=api_base_url, **kwargs)

    @staticmethod
    def _normalize_bug(bug: dict[str, Any], comments_response: dict[str, Any]) -> dict[str, str]:
        normalized = MozillaBugzillaCollector._normalize_bug(bug, comments_response)
        raw_id = str(bug["id"]).strip()
        normalized["bug_id"] = f"ECLIPSE-{raw_id}"
        normalized["source"] = "eclipse_bugzilla"
        normalized["source_url"] = ECLIPSE_SOURCE_URL.format(bug_id=raw_id)
        return normalized

    def collect_and_index(
        self,
        rag_service: Any,
        batch_size: int = 5,
        page_size: int = 50,
        product: str = "Platform",
    ) -> dict[str, Any]:
        result = self.fetch(batch_size=batch_size, page_size=page_size, product=product)
        run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "_" + uuid4().hex[:8]
        raw_path = self.data_dir / "raw" / f"eclipse_{run_id}.json"
        normalized_path = self.data_dir / "normalized" / f"eclipse_{run_id}.json"
        self._write_json(raw_path, result["raw_response"])
        normalized_records = result["normalized_records"]
        self._write_json(normalized_path, normalized_records)

        import_result = rag_service.import_records(
            normalized_records,
            collection_name=ECLIPSE_COLLECTION_NAME,
        )
        return {
            "message": "Eclipse Bugzilla collection completed.",
            "fetched_records": result["fetched_records"],
            "normalized_records": len(normalized_records),
            "indexed_records": import_result["imported_records"],
            "collection_name": ECLIPSE_COLLECTION_NAME,
            "bug_ids": [record["bug_id"] for record in normalized_records],
            "source_urls": [record["source_url"] for record in normalized_records],
            "raw_file": str(raw_path),
            "normalized_file": str(normalized_path),
            "warnings": result["warnings"],
        }


class ApacheJiraCollector(MozillaBugzillaCollector):
    """Collects and normalizes public defect reports from Apache Jira REST API."""

    def __init__(self, data_dir: Path | None = None, api_base_url: str = APACHE_JIRA_API_BASE, **kwargs: Any) -> None:
        resolved_dir = data_dir or Path(__file__).resolve().parents[3] / "data" / "apache"
        super().__init__(data_dir=resolved_dir, api_base_url=api_base_url, **kwargs)

    def fetch(self, batch_size: int = 5, page_size: int = 50, product: str = "HTTPCLIENT") -> dict[str, Any]:
        if not 1 <= batch_size <= 100:
            raise ValueError("batch_size must be between 1 and 100.")
        if not 1 <= page_size <= 100:
            raise ValueError("page_size must be between 1 and 100.")
        if not product.strip():
            raise ValueError("product must not be empty.")

        issues: list[dict[str, Any]] = []
        search_pages: list[dict[str, Any]] = []
        start_at = 0
        jql = f"project = {product.strip()} AND issuetype = Bug ORDER BY created DESC"

        while len(issues) < batch_size:
            page_limit = min(page_size, batch_size - len(issues))
            query = urlencode({
                "jql": jql,
                "startAt": start_at,
                "maxResults": page_limit,
                "fields": "summary,description,status,resolution,priority,components,created,updated,comment",
            })
            url = f"{self.api_base_url}/search?{query}"
            response = self._request_json(url)
            page_issues = response.get("issues")
            if not isinstance(page_issues, list):
                raise BugzillaAPIError(f"Apache Jira response did not contain an issues list for {url}.")
            search_pages.append({"request_url": url, "response": response})
            issues.extend(item for item in page_issues if isinstance(item, dict))
            if len(page_issues) < page_limit:
                break
            start_at += len(page_issues)

        issues = issues[:batch_size]
        normalized_records: list[dict[str, str]] = []
        seen_keys: set[str] = set()
        warnings: list[str] = []

        for issue in issues:
            key = str(issue.get("key") or "").strip()
            if not key:
                warnings.append("Skipped an Apache Jira issue with a missing key.")
                continue
            if key in seen_keys:
                continue
            seen_keys.add(key)
            normalized_records.append(self._normalize_jira_issue(issue, product=product))

        return {
            "fetched_records": len(issues),
            "normalized_records": normalized_records,
            "raw_response": {
                "source": "Apache Jira REST API",
                "api_base_url": self.api_base_url,
                "retrieved_at": datetime.now(timezone.utc).isoformat(),
                "query": {"project": product, "batch_size": batch_size, "page_size": page_size},
                "search_pages": search_pages,
            },
            "warnings": warnings,
        }

    @staticmethod
    def _normalize_jira_issue(issue: dict[str, Any], product: str = "Apache") -> dict[str, str]:
        key = str(issue["key"]).strip()
        fields = issue.get("fields") or {}
        components = fields.get("components") or []
        component_name = "unknown"
        if isinstance(components, list) and components and isinstance(components[0], dict):
            component_name = str(components[0].get("name") or "unknown").strip() or "unknown"

        status_obj = fields.get("status") or {}
        resolution_obj = fields.get("resolution") or {}
        priority_obj = fields.get("priority") or {}
        comment_block = fields.get("comment") or {}
        comments_list = comment_block.get("comments") or []
        comments_text = "\n".join(
            str(item.get("body") or "").strip()
            for item in comments_list[:5]
            if isinstance(item, dict) and item.get("body")
        ).strip()

        resolution_name = str(resolution_obj.get("name") or "").strip() if isinstance(resolution_obj, dict) else ""
        priority_name = str(priority_obj.get("name") or "medium").strip().lower() if isinstance(priority_obj, dict) else "medium"
        severity = "high" if priority_name in {"blocker", "critical"} else ("medium" if priority_name in {"major", "medium"} else "low")

        return {
            "bug_id": key,
            "summary": str(fields.get("summary") or "No summary available").strip() or "No summary available",
            "description": str(fields.get("description") or "").strip(),
            "status": str(status_obj.get("name") or "UNKNOWN").strip() if isinstance(status_obj, dict) else "UNKNOWN",
            "resolution": resolution_name,
            "comments": comments_text,
            "created_at": str(fields.get("created") or "").strip(),
            "modified_at": str(fields.get("updated") or "").strip(),
            "product": product,
            "component": component_name,
            "priority": priority_name,
            "severity": severity,
            "source": "apache_jira",
            "source_url": APACHE_JIRA_SOURCE_URL.format(issue_key=key),
        }

    def collect_and_index(
        self,
        rag_service: Any,
        batch_size: int = 5,
        page_size: int = 50,
        product: str = "HTTPCLIENT",
    ) -> dict[str, Any]:
        result = self.fetch(batch_size=batch_size, page_size=page_size, product=product)
        run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "_" + uuid4().hex[:8]
        raw_path = self.data_dir / "raw" / f"apache_{run_id}.json"
        normalized_path = self.data_dir / "normalized" / f"apache_{run_id}.json"
        self._write_json(raw_path, result["raw_response"])
        normalized_records = result["normalized_records"]
        self._write_json(normalized_path, normalized_records)

        import_result = rag_service.import_records(
            normalized_records,
            collection_name=APACHE_COLLECTION_NAME,
        )
        return {
            "message": "Apache Jira collection completed.",
            "fetched_records": result["fetched_records"],
            "normalized_records": len(normalized_records),
            "indexed_records": import_result["imported_records"],
            "collection_name": APACHE_COLLECTION_NAME,
            "bug_ids": [record["bug_id"] for record in normalized_records],
            "source_urls": [record["source_url"] for record in normalized_records],
            "raw_file": str(raw_path),
            "normalized_file": str(normalized_path),
            "warnings": result["warnings"],
        }
