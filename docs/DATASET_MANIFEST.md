# Dataset manifest

The GitHub collection consumed closed reports from original public project trackers. It used no private credentials. The selection is a study sample, not a census of all bugs. See [every included URL](../backend/benchmarks/public_ids.json) and the [fetch/index script](../backend/benchmarks/public_issues.py).

|Dataset and filter|Rows examined|Excluded|Indexed IDs added|New chunks|Missing component label|
|---|---:|---:|---:|---:|---:|
|[Mozilla PDF.js](https://github.com/mozilla/pdf.js/issues) regression|100|50|50|162|50|
|[Eclipse JDT Core](https://github.com/eclipse-jdt/eclipse.jdt.core/issues) bug|100|19|81|317|81|
|[Apache Arrow](https://github.com/apache/arrow/issues) Type: bug|1,000|40|960|2,902|8|
|Total|1,200|109|1,091|3,381|139|

One page each for Mozilla and Eclipse and ten for Apache, 100 per page in descending creation order. A further Apache request returned HTTP 422. The script now stops at ten pages. It omits pull requests, missing titles and entries marked not planned. No accepted description was blank. A component without a label may use the project field through the legacy alias mapper. This is product context, not a verified affected module. Issue descriptions are bounded excerpts. Closure does not imply a confirmed technical solution.

## Existing collections and repeatability

|Collection|Before IDs / chunks|After IDs / chunks|
|---|---|---|
|historical_bug_reports|26 / 96|26 / 96|
|mozilla_bug_reports|3 / 3|53 / 165|
|apache_bug_reports|0 / 0|960 / 2,902|
|eclipse_bug_reports|0 / 0|81 / 317|
|Historical total|29 / 99|1,120 / 3,480|
|submitted_bug_reports, excluded|184 / 184|184 / 184|

The three existing Mozilla records in the private installation retain Bugzilla IDs 10954, 14871 and 19118. They include requests for enhancements. Original Bugzilla authorship was not independently revalidated. In the default collection 85 chunks are confirmed user resolutions, nine marked synthetic and two unspecified. Do not classify unspecified records as genuine. Local synthetic examples, the demonstration and test controls are distinct from the new public sources. Repeating indexing skipped 50, 81 and 960 existing IDs and added **zero** chunks with no failed records.

## Processing and permitted use

The script uses the [GitHub issue API](https://docs.github.com/en/rest/issues/issues). It preserves repository, number, source URL, timestamps, title, state and available component label. It keeps up to 1,800 body characters, strips HTML comments, replaces common link and credential patterns and extracts recognizable error/trace lines. Redaction is best effort. The public fetch does not retrieve comment threads, patches, severity or verified causes. Generic imports accept these fields where supplied. Local ID prefix GH plus source and number separates repositories. Full details of MiniLM, 800-character windows and 150-character overlap are in the [RAG specification](rag_architecture.md).

No blanket redistribution license for issue text was established. Project code licenses do not establish the rights for every contribution. Follow [GitHub terms](https://docs.github.com/en/site-policy/github-terms/github-terms-of-service) and [acceptable use](https://docs.github.com/en/site-policy/acceptable-use-policies/github-acceptable-use-policies). Use the original links to review records. Raw downloads, vector stores and private backups are excluded. The source-only archive also excludes the legacy normalized sample.

Run fetch and index from the [README](../README.md) with writers stopped and the stores backed up. Inspect the collection counts. GitHub availability, rate limits, edits and later pages can change a fresh run. The URL manifest fixes membership for auditing, not immutable body contents. For an updated corpus revise probe IDs only after independent relevance labeling.

## M3.3 verification

The [public patch study](M3_3_PATCH_STUDY.md) records four verified regression pairs and their remediation reviews. Triage now recognizes native crashes and cosmetic wording. Duplicate detection checks competing triggers and corroborating title terms.
