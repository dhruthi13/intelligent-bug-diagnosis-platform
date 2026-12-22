# Remaining limitations and operational risks

- The source archive deliberately excludes private vector files and report bodies. Exact production counts will differ on a clean installation. Upstream reports can be edited or withdrawn. No general permission to redistribute issue content is assumed.
- The existing Git history includes raw public tracker exports containing contact information. They are untracked for the next commit but reachable from history. Do not publish that history as a sanitized submission. The archive is the recommended starting point.
- 16 legacy completed rows lack later stages. Ten pending and two partial rows need review. Existing reports were deliberately left unchanged. Retry only after reviewing the report, because retry replaces stored analysis.
- Matching title/description pairs do not demonstrate independent duplicate truth. The calibration pairs are small. The three public paraphrases helped calibrate title corroboration. Exact top-one retrieval does not validate every lower-ranked hit.
- Five synthetic controls are separate from four [verified upstream patches](M3_3_PATCH_STUDY.md) from one library. Both additional triage misses were fixed. These are regression results on known inputs.
- Log matching is format dependent. Very long records can be truncated by upload, collector and encoder limits. ZIP and multi-report bug uploads are unsupported. Use administrative dataset import for a collection.
- A timed-out agent thread can still finish. The system cannot roll back SQLite and Chroma together. Review approval flags after failure. Uploaded traces and approved text require human redaction.
- SMTP delivery was not performed against a real inbox. Real paid provider calls and fresh-machine installation were not verified. System Information tracks successful tests in memory, so Test Connection must be repeated after restart.
- Nonfatal diagnostics include Chroma/PostHog capture signature warnings on the installed versions, the Starlette/AnyIO deprecation, a React act warning in the existing export test and three Fast Refresh lint warnings. Test success is separate from these warnings.
- No production browser session was used to impersonate a user. Authenticated workflow measurements use isolated FastAPI clients and mocked frontend tests. These are not a real-user browser acceptance signoff.
