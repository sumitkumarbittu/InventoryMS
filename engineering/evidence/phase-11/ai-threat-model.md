# Phase 11 AI extension threat model

## Boundaries

- **Untrusted input:** provider output and any future retrieved product, supplier or dataset text. None may set roles, approval status, action IDs, SQL or stock quantities by instruction.
- **Trusted server input:** authenticated `Principal`, registered action specification, validated structured facts, current resource version and configured feature flag. React does not enforce permission alone.
- **Disabled runtime:** provider registration and action invocation are absent from the live API. No secret, token or complete research dataset enters a provider request. The capability API returns only IDs, context, availability and reason.

## Controls verified in Phase 11

| Threat | Control | Evidence |
| --- | --- | --- |
| Prompt injection through imported text | Provider protocol accepts a bounded typed facts model with `extra=forbid`; no retrieved prose or SQL tool is supplied. Provider narrative is inert data. | `tests/gates/phase11/test_ai_actions.py` rejects extra fields and non-read actions. |
| Fabricated numeric explanation | A structured claim must exactly match a supplied numeric fact and the same source SHA-256. Narrative digits are rejected. | Valid, altered-value and altered-hash tests. |
| Privilege escalation | Reader sees no writer slot; write proposal requires a writer principal. Backend checks precede provider use. | API and ledger negative tests, reader browser journey. |
| Autonomous mutation | No live invocation or order executor endpoint; read gateway has no database write dependency. | POST requests return 404/405; writer browser journey shows no AI order control. |
| Paid or stalled provider | Zero-cent budget and bounded timeout. A missing provider leaves normal workflows available. | Cost, timeout, failure and disabled-browser tests. |
| Approval replay or stale payload | Random nonce, canonical payload hash, actor, expiry and resource version; lock guards consume. | Wrong actor/payload/version, expiry and eight-way concurrency tests. |
| Sensitive data leakage | The provider sees only validated facts; error text is generic, and audit events omit payload and credentials. | Extra-token and provider-exception tests. |

The process-local approval ledger is a framework reference, not authorization to activate AI writes. A durable PostgreSQL ledger, effective-grant verification, transactional audit and renewed security review are prerequisites for any future live write integration. The current deployment has no AI provider and performs no external AI calls. No G13 credential risk is remediated here; ADR-009 and CREDENTIAL-01 remain binding.
