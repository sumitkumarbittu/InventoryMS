# G12 requirement and synopsis traceability audit

Date: 2026-12-06. This reconciles all 41 approved registry requirements with the original 26-page synopsis (SHA-256 `f8847b03b1abc0e126889a588cb74c5ad92a27cca86aa5f08436778979be9515`) and `engineering/requirements/SOURCE_MAP.md`. Status reflects evidence at this review, not a G12 authorization.

The synopsis maps operational parity to pages 6–8 and 20, data/forecast/risk/reporting to pages 11–19, and experiments/outcomes to pages 19–25. User-approved FastAPI, React and Supabase replace the synopsis Flask/HTML architecture. No autonomous ordering, deep learning or synthetic cross-dataset supply chain is claimed.

| ID | Assessment | Primary current implementation | Retained test or evidence |
| --- | --- | --- | --- |
| OPS-01 | Implemented; retained G12 CI passed at f4dc2d4c | `frontend/src/pages/ResourcePage.tsx` | `tests/gates/phase05/test_coverage.py` |
| OPS-02 | Implemented; retained G12 CI passed at f4dc2d4c | `frontend/src/pages/ResourcePage.tsx` | `tests/gates/phase05/test_coverage.py` |
| OPS-03 | Implemented; retained G12 CI passed at f4dc2d4c | `frontend/src/pages/ResourcePage.tsx` | `tests/gates/phase05/test_coverage.py` |
| OPS-04 | Implemented; retained G12 CI passed at f4dc2d4c | `frontend/src/pages/ResourcePage.tsx` | `tests/gates/phase05/test_coverage.py` |
| OPS-05 | Implemented; retained G12 CI passed at f4dc2d4c | `frontend/src/pages/ResourcePage.tsx` | `tests/gates/phase05/test_coverage.py` |
| OPS-06 | Implemented; retained G12 CI passed at f4dc2d4c | `frontend/src/pages/ResourcePage.tsx` | `tests/gates/phase05/test_coverage.py` |
| ENG-01 | Implemented; retained G12 CI passed at f4dc2d4c | `frontend/src/App.tsx` | `tests/gates/phase01/test_foundation.py` |
| ENG-02 | Implemented; retained G12 CI passed at f4dc2d4c | `frontend/package-lock.json` | `tests/gates/phase12/test_performance_budget.py` |
| SEC-01 | Implemented for development; CREDENTIAL-01 open at G13 | `scripts/security/verify_runtime_permissions.py` | `tests/gates/phase12/test_alerts.py` |
| SEC-02 | Implemented; retained G12 CI passed at f4dc2d4c | `backend/app/alerts.py` | `tests/gates/phase12/test_alerts.py` |
| DB-01 | Implemented; retained G12 CI passed at f4dc2d4c | `backend/migrations/versions/0001_native_inventory.py` | `tests/gates/phase02/test_postgres.py` |
| DB-02 | Implemented; cloud performance targets passed; G13 release controls open | `backend/db/budget.py` | `tests/gates/phase12/test_performance_budget.py` |
| API-01 | Implemented; retained G12 CI passed at f4dc2d4c | `backend/app/analytics.py` | `tests/gates/phase04/test_frontend_contract.py` |
| UI-01 | Implemented; retained G12 CI passed at f4dc2d4c | `frontend/src/App.css` | `tests/gates/phase12/test_visual_evidence.py` |
| UI-02 | Implemented; retained G12 CI passed at f4dc2d4c | `frontend/src/pages/Predictive.css` | `tests/gates/phase12/test_visual_evidence.py` |
| DATA-01 | Implemented; retained G12 CI passed at f4dc2d4c | `frontend/src/pages/Datasets.tsx` | `frontend/e2e/datasets.spec.ts` |
| DATA-02 | Implemented; retained G12 CI passed at f4dc2d4c | `frontend/src/pages/Datasets.tsx` | `frontend/e2e/datasets.spec.ts` |
| DATA-03 | Implemented; retained G12 CI passed at f4dc2d4c | `scripts/data/phase06.py` | `tests/gates/phase06/test_data_pipeline.py::test_actual_source_integrity_and_isolated_outputs` |
| ML-01 | Implemented; retained G12 CI passed at f4dc2d4c | `frontend/src/pages/Predictive.css` | `frontend/e2e/predictive.spec.ts` |
| ML-02 | Implemented; retained G12 CI passed at f4dc2d4c | `frontend/src/pages/Predictive.css` | `frontend/e2e/predictive.spec.ts` |
| ML-03 | Implemented; retained G12 CI passed at f4dc2d4c | `frontend/src/pages/Predictive.css` | `frontend/e2e/predictive.spec.ts` |
| ML-04 | Implemented; retained G12 CI passed at f4dc2d4c | `frontend/src/pages/Predictive.css` | `frontend/e2e/predictive.spec.ts` |
| INT-01 | Implemented; retained G12 CI passed at f4dc2d4c | `frontend/src/pages/Predictive.css` | `frontend/e2e/predictive.spec.ts` |
| INT-02 | Implemented; retained G12 CI passed at f4dc2d4c | `frontend/src/pages/Predictive.css` | `frontend/e2e/predictive.spec.ts` |
| INT-03 | Implemented; retained G12 CI passed at f4dc2d4c | `frontend/src/pages/Predictive.css` | `frontend/e2e/predictive.spec.ts` |
| INT-04 | Implemented; retained G12 CI passed at f4dc2d4c | `frontend/src/pages/OperationalInsights.tsx` | `tests/gates/phase12/test_operational_insights.py` |
| INT-05 | Implemented; retained G12 CI passed at f4dc2d4c | `frontend/src/pages/OperationalInsights.tsx` | `tests/gates/phase12/test_operational_insights.py` |
| INT-06 | Implemented; retained G12 CI passed at f4dc2d4c | `frontend/src/pages/Predictive.css` | `frontend/e2e/predictive.spec.ts` |
| INT-07 | Implemented; retained G12 CI passed at f4dc2d4c | `frontend/src/pages/OperationalInsights.tsx` | `tests/gates/phase12/test_alerts.py` |
| RES-01 | Verified at G10/G11; retained G12 CI passed at f4dc2d4c | `frontend/src/pages/Research.css` | `frontend/e2e/research.spec.ts` |
| RES-02 | Implemented; retained G12 CI passed at f4dc2d4c | `scripts/research/validation_diagnostics.py` | `tests/gates/phase10/test_validation_diagnostics.py` |
| REP-01 | Implemented; retained G12 CI passed at f4dc2d4c | `frontend/src/pages/Research.css` | `frontend/e2e/research.spec.ts` |
| AI-01 | Verified at G10/G11; retained G12 CI passed at f4dc2d4c | `backend/app/main.py` | `frontend/e2e/ai-disabled.spec.ts` |
| AI-02 | Implemented; retained G12 CI passed at f4dc2d4c | `backend/app/main.py` | `frontend/e2e/ai-disabled.spec.ts` |
| DEP-01 | Deferred to G13; not verified | `Not implemented` | `None` |
| DOC-01 | Deferred to G13; not verified | `Not implemented` | `None` |
| UI-03 | Implemented; retained G12 CI passed at f4dc2d4c | `frontend/src/pages/ResourcePage.tsx` | `tests/gates/phase12/test_final_operations.py` |
| UI-04 | Implemented; retained G12 CI passed at f4dc2d4c | `frontend/src/App.css` | `tests/gates/phase12/test_visual_evidence.py` |
| OPS-07 | Implemented; retained G12 CI passed at f4dc2d4c | `frontend/src/pages/OperationForm.tsx` | `tests/gates/phase12/test_final_operations.py` |
| UI-05 | Technical checks pass; owner reports native VoiceOver checklist passed; final visual acceptance open | `frontend/src/auth.tsx` | `tests/gates/phase12/test_visual_evidence.py` |
| UI-06 | Implemented; final human visual acceptance open | `scripts/validation/phase12_final_visual.py` | `tests/gates/phase12/test_visual_evidence.py` |

## Open acceptance conditions

- The earlier direct-host cloud reads missed the 500 ms targets. The owner-authorized session-pooler benchmark measured API read/search/write p95 199.625/207.779/349.742 ms over 100 samples each, with exact-ID fixture cleanup. The ten-user mixed workload p95 was 1,151.991 ms with zero errors; no mixed-latency target was approved.
- 64 Axe scans found zero automated WCAG 2.2 AA violations. Computed foreground/background contrast for 952 Axe-inconclusive nodes met at least 6.31:1. The owner reported the native VoiceOver checklist passed. Final human visual acceptance remains unsigned.
- G12 retained CI passed 23/23 commands at f4dc2d4c, but the final evidence commit requires a rerun. G02 needs its refreshed signed security decision; G12 needs the final signed visual decision. G13 deployment and documentation remain deferred by specification. CREDENTIAL-01 stays open for production release.
- The M5 held-out WAPE of 92.938% and negative or weak research findings remain unchanged. Research datasets remain separate from operational data.
