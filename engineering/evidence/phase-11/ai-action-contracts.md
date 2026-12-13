# Phase 11 optional AI action contracts

The application has no configured AI provider, external AI request path, paid API dependency, SQL tool or executable order action. Reader and writer browser journeys continued to load the predictive and research workspaces while AI remained disabled. The authenticated `GET /api/v1/ai/capabilities?context=...` endpoint exposes typed contextual slot metadata and `GET /api/v1/ai/health` reports the disabled state. The current React UI hides AI controls, as required when no provider is configured. A reader never receives the writer-only replenishment slot. The endpoint has no matching action-execution POST route.

`backend/app/ai_actions.py` defines two future action contracts:

| Action ID | Context | Role | Kind | Budget | Timeout | Current availability |
| --- | --- | --- | --- | ---: | ---: | --- |
| `explain_forecast` | predictive | reader | read | 0 cents | 3 seconds | disabled, no provider |
| `review_replenishment_draft` | replenishment | writer | write | 0 cents | 3 seconds | disabled, no executor |

The provider protocol receives only validated series ID, source SHA-256, forecast units and optional risk score. Extra fields, including tokens and arbitrary product/vendor text, fail validation. Structured numeric output must match a supplied fact and source hash; unstructured narrative cannot contain numerical claims. Over-budget, malformed, timed-out and failed provider responses return a generic error and record only actor, action ID and outcome through an audit-sink interface. No measured forecast is replaced with provider text.

`EphemeralApprovalLedger` implements the reference write-approval lifecycle for future adapters. A writer proposes a typed action with canonical payload hash, actor identity, resource version, random nonce and maximum five-minute expiry. The same identified writer confirms the exact request; an atomic consume succeeds once and rejects changed payload, changed version, changed actor, expiry and replay. The ledger is intentionally process-local and **no live write action uses it**. Enabling writes later requires a durable transactional PostgreSQL approval ledger, a resource-version read in the same transaction, an audit record and reviewed least-privilege grants. This limitation prevents a process restart from creating a false claim of durable approval safety. Phase 11 introduces no database migration or permission change.

The Phase 11 tests exercise successful typed read validation with an isolated fake provider, permission denial, disabled-provider behavior, prompt-field rejection, provenance mismatch, malformed response, paid-cost rejection, provider failure, timeout, expired/stale/forged approvals and concurrent replay. The browser suite uses individual reader/writer identities and the real isolated PostgreSQL test API to confirm both existing workspaces work without an AI provider or an autonomous order control. These tests do not claim a live AI provider or a production write action exists.
