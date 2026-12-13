# G12 defect register, 2026-12-06

| ID | Status | Evidence and required resolution |
| --- | --- | --- |
| `SUPPLIER-RELIABILITY-01` | Closed for implemented function | Delivery-based analysis and unavailable state passed isolated PostgreSQL/browser tests. The Sandbox has no observed deliveries, so no live reliability rate is asserted. |
| `ABC-CLASSIFICATION-01` | Closed for implemented function | Known cost/currency and labelled revenue proxy are classified by separate currency. Unknown/mixed values remain unavailable. Legacy analytics monetary aggregation was corrected and focused regression passed. |
| `PREDICTIVE-ALERTS-01` | Closed for implemented function | Private persistent lifecycle, reader/writer authorization, actor audit and runtime grant evidence passed local PostgreSQL and browser tests. G00–G11 retained technical CI passed on commit `db51f09f`. |
| `G12-CLOUD-PERF-01` | Closed for approved sequential targets | Owner-authorized read-only transaction optimization and Sandbox synthetic API run measured read/search/write p95 199.625/207.779/349.742 ms, each over 100 calls; exact-ID cleanup verified. Ten-user mixed p95 1,151.991 ms remains reported as a limitation; no concurrent latency target was approved. See `performance-budget.md` and `benchmark-results.json`. |
| `G12-VOICEOVER-01` / `UI-05` | Closed for technical review; final G12 visual acceptance pending | Automated Axe 64 scans: zero violations. Computed style audit of all 952 inconclusive nodes found minimum 6.31:1 contrast. Owner reported the native VoiceOver checklist passed on 2026-12-06; this manual result is separate from the browser automation. |
| G12 visual acceptance | Open | 64 full-resolution screenshots and checksum manifest prepared; owner has not signed final visual acceptance. |
| `CREDENTIAL-01` | Open at G13 | The Sandbox administrator password appeared twice in chat tool output. The owner chose rotation; the new login worked and the old login failed. Runtime access through the Sandbox session pooler works. Final G13 credential and production security review remains mandatory. |

No performance target was relaxed. G12 attestation and production release are not claimed.
