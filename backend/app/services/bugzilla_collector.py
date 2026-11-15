import json
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from uuid import uuid4


BUGZILLA_API_BASE = "https://bugzilla.mozilla.org/rest"
BUGZILLA_SOURCE_URL = "https://bugzilla.mozilla.org/show_bug.cgi?id={bug_id}"
MOZILLA_COLLECTION_NAME = "mozilla_bug_reports"
MAX_BATCH_SIZE = 100
BUG_FIELDS = (
    "id",
    "summary",
    "status",
    "resolution",
    "creation_time",
    "last_change_time",
    "product",
    "component",
    "priority",
    "severity",
)


class BugzillaAPIError(RuntimeError):
    pass


class MozillaBugzillaCollector:
    def __init__(
        self,
        data_dir: Path | None = None,
        api_base_url: str = BUGZILLA_API_BASE,
        timeout_seconds: float = 20,
        max_retries: int = 3,
        retry_backoff_seconds: float = 0.5,
        request_interval_seconds: float = 0.2,
        opener: Callable[..., Any] = urlopen,
        sleep: Callable[[float], None] = time.sleep,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        self.data_dir = data_dir or Path(__file__).resolve().parents[3] / "data" / "mozilla"
        self.api_base_url = api_base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self.max_retries = max_retries
        self.retry_backoff_seconds = retry_backoff_seconds
        self.request_interval_seconds = request_interval_seconds
        self.opener = opener
        self.sleep = sleep
        self.monotonic = monotonic
        self._last_request_at: float | None = None

    def _wait_for_rate_limit(self) -> None:
        if self._last_request_at is None:
            return
        elapsed = self.monotonic() - self._last_request_at
        wait_seconds = self.request_interval_seconds - elapsed
        if wait_seconds > 0:
            self.sleep(wait_seconds)

    def _request_json(self, url: str) -> dict[str, Any]:
        request = Request(
            url,
            headers={
                "Accept": "application/json",
                "User-Agent": "IntelligentBugDiagnosisPlatform/1.0 (Mozilla public bug data collector)",
            },
        )
        for attempt in range(self.max_retries + 1):
            self._wait_for_rate_limit()
            self._last_request_at = self.monotonic()
            try:
                with self.opener(request, timeout=self.timeout_seconds) as response:
                    body = response.read().decode("utf-8")
                payload = json.loads(body)
                if not isinstance(payload, dict):
                    raise BugzillaAPIError(f"Bugzilla returned a non-object JSON response for {url}.")
                faults = payload.get("faults")
                if faults:
                    raise BugzillaAPIError(f"Bugzilla API reported a fault for {url}: {faults}")
                return payload
            except HTTPError as exc:
                retryable = exc.code == 429 or 500 <= exc.code < 600
                if not retryable or attempt == self.max_retries:
                    raise BugzillaAPIError(f"Bugzilla returned HTTP {exc.code} for {url}.") from exc
                retry_after = exc.headers.get("Retry-After") if exc.headers else None
                wait_seconds = None
                try:
                    wait_seconds = float(retry_after) if retry_after else None
                except ValueError:
                    if retry_after:
                        try:
                            retry_at = parsedate_to_datetime(retry_after)
                            if retry_at.tzinfo is None:
                                retry_at = retry_at.replace(tzinfo=timezone.utc)
                            wait_seconds = (retry_at - datetime.now(timezone.utc)).total_seconds()
                        except (TypeError, ValueError, OverflowError):
                            wait_seconds = None
                if wait_seconds is not None:
                    wait_seconds = min(max(wait_seconds, 0.0), 30.0)
                self.sleep(
                    wait_seconds
                    if wait_seconds is not None
                    else self.retry_backoff_seconds * (2**attempt)
                )
            except (URLError, TimeoutError, OSError) as exc:
                if attempt == self.max_retries:
                    raise BugzillaAPIError(f"Unable to reach Bugzilla at {url}: {exc}") from exc
                self.sleep(self.retry_backoff_seconds * (2**attempt))
            except json.JSONDecodeError as exc:
                raise BugzillaAPIError(f"Bugzilla returned invalid JSON for {url}.") from exc
        raise BugzillaAPIError(f"Bugzilla request failed after {self.max_retries + 1} attempts: {url}")

    def fetch(self, batch_size: int = 5, page_size: int = 50, product: str = "Firefox") -> dict[str, Any]:
        if not 1 <= batch_size <= MAX_BATCH_SIZE:
            raise ValueError(f"batch_size must be between 1 and {MAX_BATCH_SIZE}.")
        if not 1 <= page_size <= MAX_BATCH_SIZE:
            raise ValueError(f"page_size must be between 1 and {MAX_BATCH_SIZE}.")
        if not product.strip():
            raise ValueError("product must not be empty.")

        bugs: list[dict[str, Any]] = []
        search_pages: list[dict[str, Any]] = []
        offset = 0
        while len(bugs) < batch_size:
            page_limit = min(page_size, batch_size - len(bugs))
            query = urlencode(
                {
                    "product": product,
                    "limit": page_limit,
                    "offset": offset,
                    "order": "creation_time",
                    "include_fields": ",".join(BUG_FIELDS),
                }
            )
            url = f"{self.api_base_url}/bug?{query}"
            response = self._request_json(url)
            page_bugs = response.get("bugs")
            if not isinstance(page_bugs, list):
                raise BugzillaAPIError(f"Bugzilla response did not contain a bugs list for {url}.")
            search_pages.append({"request_url": url, "response": response})
            bugs.extend(item for item in page_bugs if isinstance(item, dict))
            if len(page_bugs) < page_limit:
                break
            offset += len(page_bugs)

        bugs = bugs[:batch_size]
        comment_responses: list[dict[str, Any]] = []
        normalized_records: list[dict[str, Any]] = []
        seen_bug_ids: set[str] = set()
        warnings: list[str] = []

        for bug in bugs:
            raw_id = bug.get("id")
            bug_id = str(raw_id).strip() if raw_id is not None else ""
            if not bug_id.isdigit():
                warnings.append("Skipped a Bugzilla record with a missing or invalid ID.")
                continue
            if bug_id in seen_bug_ids:
                continue
            seen_bug_ids.add(bug_id)

            comments_url = f"{self.api_base_url}/bug/{bug_id}/comment"
            comments_response = self._request_json(comments_url)
            comment_responses.append(
                {"bug_id": int(bug_id), "request_url": comments_url, "response": comments_response}
            )
            normalized_records.append(self._normalize_bug(bug, comments_response))

        return {
            "fetched_records": len(bugs),
            "normalized_records": normalized_records,
            "raw_response": {
                "source": "Mozilla Bugzilla REST API",
                "api_base_url": self.api_base_url,
                "retrieved_at": datetime.now(timezone.utc).isoformat(),
                "query": {"product": product, "batch_size": batch_size, "page_size": page_size},
                "search_pages": search_pages,
                "comments": comment_responses,
            },
            "warnings": warnings,
        }

    @staticmethod
    def _normalize_bug(bug: dict[str, Any], comments_response: dict[str, Any]) -> dict[str, str]:
        bug_id = str(bug["id"]).strip()
        bugs_with_comments = comments_response.get("bugs", {})
        bug_comments = bugs_with_comments.get(bug_id, {}) if isinstance(bugs_with_comments, dict) else {}
        comments = bug_comments.get("comments", []) if isinstance(bug_comments, dict) else []
        description = ""
        if isinstance(comments, list):
            for comment in comments:
                if isinstance(comment, dict) and comment.get("text"):
                    description = str(comment["text"]).strip()
                    break

        def value(field: str, fallback: str = "") -> str:
            raw_value = bug.get(field)
            return str(raw_value).strip() if raw_value is not None else fallback

        return {
            "bug_id": f"MOZ-{bug_id}",
            "summary": value("summary", "No summary available") or "No summary available",
            "description": description,
            "status": value("status", "UNKNOWN") or "UNKNOWN",
            "resolution": value("resolution"),
            "created_at": value("creation_time"),
            "modified_at": value("last_change_time"),
            "product": value("product", "unknown") or "unknown",
            "component": value("component", "unknown") or "unknown",
            "priority": value("priority", "unknown") or "unknown",
            "severity": value("severity", "unknown") or "unknown",
            "source": "mozilla_bugzilla",
            "source_url": BUGZILLA_SOURCE_URL.format(bug_id=bug_id),
        }

    def collect_and_index(
        self,
        rag_service: Any,
        batch_size: int = 5,
        page_size: int = 50,
    ) -> dict[str, Any]:
        result = self.fetch(batch_size=batch_size, page_size=page_size)
        run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "_" + uuid4().hex[:8]
        raw_path = self.data_dir / "raw" / f"bugzilla_{run_id}.json"
        normalized_path = self.data_dir / "normalized" / f"bugzilla_{run_id}.json"
        self._write_json(raw_path, result["raw_response"])
        normalized_records = result["normalized_records"]
        self._write_json(normalized_path, normalized_records)

        import_result = rag_service.import_records(
            normalized_records,
            collection_name=MOZILLA_COLLECTION_NAME,
        )
        return {
            "message": "Mozilla Bugzilla collection completed.",
            "fetched_records": result["fetched_records"],
            "normalized_records": len(normalized_records),
            "indexed_records": import_result["imported_records"],
            "collection_name": MOZILLA_COLLECTION_NAME,
            "bug_ids": [record["bug_id"] for record in normalized_records],
            "source_urls": [record["source_url"] for record in normalized_records],
            "raw_file": str(raw_path),
            "normalized_file": str(normalized_path),
            "warnings": result["warnings"],
        }

    @staticmethod
    def _write_json(path: Path, payload: Any) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
