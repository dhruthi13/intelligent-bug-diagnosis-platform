# Final demonstration

Use an isolated working copy with an empty application database for predictable duplicate labels. Avoid submitting demonstration records to a personal account. The exact recorded run is available in [verification.json](../backend/benchmarks/verification.json). The standalone replay command is `..\.venv\Scripts\python.exe -m benchmarks.verify` from backend. It copies the application, registers a temporary first administrator, sends API requests and writes the sanitized output.

## Presentation sequence

1. Show the architecture and the separation of submitted and historical data. Start the two servers as described in the README. Use an administrator in the demonstration copy.
2. Open Historical Knowledge Base. Explain the [public snapshot](DATASET_MANIFEST.md), show the three source filters and compare counts. Use the existing indexed installation for a read-only walkthrough or import the public snapshot while the isolated backend is stopped. An isolated run without imported data is used for the five initial unmatched labels.
3. Search for “Trailing whitespace in PDF search makes the wrong text highlighted”. Check GH-MOZILLA-22748. Then demonstrate GH-ECLIPSE-5888 with “Java compiler null pointer in TypePattern isUnconditional” and GH-APACHE-56040 with “Windows 2022 CI jobs fail because unzip is unavailable”. Verify source URLs and similarities. The captured scaling experiment used a dedicated collection.
4. Submit the five examples below using Submit Bug. For each, expand History, then open Diagnosis Details. Compare user input, extraction, ranked hypothesis, retrieval, recommendation, validation and status. Show Code Fix on a supported source example without applying any changes.
5. Follow [the approval walkthrough](KNOWLEDGE_BASE_GROWTH.md) for the first report. Show the before/after summary and repeat approval. Submit the paraphrase. Show its retrieved ID and the historical resolution separately from the suggested action.
6. In Defect Pattern Analytics filter Python and API. In the isolated run this gives two reports, both high, and one confirmed resolution. Expand component and remediation detail, inspect the trend and reset the filters.
7. In Evaluation & Testing compare the live 16-case metrics to the offline report, including the two repaired triage cases and the [public patch study](M3_3_PATCH_STUDY.md). Explain the difference between duplicate classification and search rank. Close with measured latency and limitations. The optional Council requires Test Connection after restart.

## Worked inputs

Each case uses project Academic demonstration and environment Local development. The log line is also the observed behavior. Initial historical evidence is absent in the isolated run. The second synthetic-control run uses a distinct authored prior record for each case. Function locations are labels in the supplied traces, not necessarily literal line numbers in the abbreviated snippet.

### 1. Report API fails on zero days

**Python · API** — The reports endpoint fails with HTTP 500 when the requested day count is zero.

Call /reports with days=0. Return HTTP 400 for zero days and preserve valid averages.

```python
def average(total, days):
    return total / days
```

```text
ZeroDivisionError: division by zero
File "reports.py", line 2, in average
```

Expected and observed severity / priority were high / high. The component was API. Expected exception ZeroDivisionError matched. Observed frame reports.py line 2 in average. Expected and observed duplicate status was New / No Significant Match.

**Reference cause.** The division uses days without checking zero.

**Generated hypothesis.** Missing zero-denominator guard before arithmetic division. Inspect denominator days. (score 0.75).

**Proposed action.** At reports.py · average · line 2, validate the denominator before division. Handle zero at the API boundary without an unhandled exception. Preserve the reported contract: Return HTTP 400 for zero days and preserve valid averages.

**Validation.** days=0 returns 400 / total=9 and days=2 returns 4.5. The historical control retrieved CONTROL-0. Execution status was completed.

### 2. Database pool exhausted on error

**Java · Database** — All users lose database access after failed queries leak borrowed connections.

Force repeated query exceptions until the pool is exhausted. Return the connection after success and failure.

```java
Connection c = pool.getConnection();
runQuery(c);
c.close();
```

```text
java.sql.SQLException: connection pool exhausted
at app.Dao.query(Dao.java:42)
```

Expected and observed severity / priority were critical / urgent. The component was Database. Expected exception SQLException matched. Observed frame Dao.java line 42 in query. Expected and observed duplicate status was New / No Significant Match.

**Reference cause.** An exception skips close and retains the borrowed connection.

**Generated hypothesis.** Connection/resource pool lifecycle is exhausted or not released (score 0.62).

**Proposed action.** At Dao.java · query · line 42, release borrowed connections in finally or a scoped resource block. Bound retries and pool waits. Preserve the reported contract: Return the connection after success and failure.

**Validation.** Connection returned after query throws / Repeated failures do not exhaust the pool. The historical control retrieved CONTROL-1. Execution status was completed.

### 3. Profile page fails for guests

**JavaScript · Frontend** — The page fails when rendering a guest account with a null profile.

Open the profile page without a saved profile. Show Guest when the profile is missing.

```javascript
function display(profile) { return profile.name; }
```

```text
TypeError: Cannot read properties of null (reading 'name')
at display (/src/profile.js:8:4)
```

Expected and observed severity / priority were high / high. The component was Frontend. Expected exception TypeError matched. Observed frame profile.js line 8 in display. Expected and observed duplicate status was New / No Significant Match.

**Reference cause.** display dereferences a null profile.

**Generated hypothesis.** Missing null/invalid-object guard or stale object reference (score 0.62).

**Proposed action.** At profile.js · display · line 8, check for a missing object before property access and handle the absent profile explicitly. Preserve the reported contract: Show Guest when the profile is missing.

**Validation.** Null profile renders Guest / Named profile retains its name. The historical control retrieved CONTROL-2. Execution status was completed.

### 4. Expired session returns server error

**Python · Authentication** — Authentication fails with HTTP 500 instead of rejecting an expired session.

Request a protected page after session expiry. Return HTTP 401 and require reauthentication.

```python
def verify(session):
    if session.expired:
        raise AuthenticationError('expired session')
```

```text
AuthenticationError: expired session
File "auth.py", line 3, in verify
```

Expected and observed severity / priority were high / high. The component was Authentication. Expected exception AuthenticationError matched. Observed frame auth.py line 3 in verify. Expected and observed duplicate status was New / No Significant Match.

**Reference cause.** The expiry exception has no translation to an HTTP 401 response.

**Generated hypothesis.** Session expiry is detected but the exception may reach the HTTP boundary without an authentication response. Check the exception handler for the protected route. (score 0.75).

**Proposed action.** At auth.py · verify · line 3, map the session expiry exception to the specified authentication response at the HTTP boundary. Keep token checks in place. Preserve the reported contract: Return HTTP 401 and require reauthentication.

**Validation.** Expired session rejected / Current session accepted. The historical control retrieved CONTROL-3. Execution status was completed.

### 5. Missing dictionary key fails import

**Python · Import** — Import fails when a customer row lacks the required region key.

Import a row without region. Reject the row with a clear missing region error.

```python
def region(row):
    return row['region']
```

```text
KeyError: 'region'
File "importer.py", line 2, in region
```

Expected and observed severity / priority were high / high. The component was Import. Expected exception KeyError matched. Observed frame importer.py line 2 in region. Expected and observed duplicate status was New / No Significant Match.

**Reference cause.** Direct indexing assumes the region field exists.

**Generated hypothesis.** Missing dictionary/map key check before lookup (score 0.62).

**Proposed action.** At importer.py · region · line 2, check for the required key before lookup. Distinguish missing entries from valid zero values. Preserve the reported contract: Reject the row with a clear missing region error.

**Validation.** Missing field rejected / Present field returned unchanged. The historical control retrieved CONTROL-4. Execution status was completed.
