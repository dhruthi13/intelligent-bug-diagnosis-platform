# M4 Unit and Integration Test Cases

| Serial | Test Case | Procedure | Condition | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|---|
| 1 | User registration | POST valid registration | New unique user | 200 and hashed-password account | 200 in test suite | Passed |
| 2 | Invalid login | POST wrong password | Existing account | 401 | 401 in test suite | Passed |
| 3 | Bug submission | POST valid bug | Required fields | Stored bug and agent output | 200 in test suite | Passed |
| 4 | Empty bug | POST missing description | Invalid payload | 422 | 422 in test suite | Passed |
| 5 | Invalid upload | Upload .exe | Unsupported format | 400 | 400 in test suite | Passed |
| 6 | Bug classification | Execute triage tests | Severities/components | Structured triage output | Suite passed | Passed |
| 7 | Log parsing | Execute Python/Java tests | Valid traces | Extracted fields | Suite passed | Passed |
| 8 | Root-cause and duplicate | Execute M3 tests | Historical evidence | Structured M3 output | Suite passed | Passed |
| 9 | Analytics | GET analytics with filters | Empty/real data | Actual aggregate counts | Suite passed | Passed |
| 10 | KB resolution | Resolve then approve bug | Valid confirmed resolution | Approved and indexed | Suite passed | Passed |
| 11 | Missing resolution | Approve short resolution | Invalid payload | 422 | Suite passed | Passed |
| 12 | Code preset | Generate preset and diff | Python preset | Proposed code and unified diff | Suite passed | Passed |
| 13 | Missing code | Generate unknown custom fix | Source absent | insufficient_evidence | Suite passed | Passed |
| 14 | Council disagreement | Moderate two disagreeing models | Mocked scorecards | Agreement below 100% | Suite passed | Passed |
| 15 | Provider/live integrations | Configure/test external provider | API key/endpoint | Unverified without live credentials | Not run | Pending |
