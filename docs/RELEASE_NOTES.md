# InventoryMS v1.0.0 release candidate notes

**State:** Phase 13 preparation. The application functionality is frozen at the G12-authorized base commit `f1bbcb7c`. This document and a local release-candidate tag do not constitute a production release.

The candidate includes a FastAPI operational API, React workspaces, individual revocable user tokens, least-privilege PostgreSQL runtime access, source-specific data engineering, a validation-selected M5 research model, stockout analysis, dynamic replenishment decision support, persistent alerts, ABC and supplier insights, and a paired historical policy comparison. The former Flask source remains archived in the repository and baseline tag.

G12's final retained verification passed 23 of 23 checks at its verified commit. M5 held-out WAPE was 92.938%; forecast-assisted simulation improved fill by three units of 1,718 and did not reduce stockout days. Ten-user Supabase Sandbox mixed latency p95 was 1,151.991 ms; zero unexpected errors occurred. These limits remain visible in the research and performance reports.

**Release blockers:** `CREDENTIAL-01` incident closure; external HTTPS deployment and real smoke; recovery/restart verification; approved production environment and backup/restore; G13 technical verification; and the owner's signed production-release decision. No paid infrastructure or production release has been authorized or executed.
