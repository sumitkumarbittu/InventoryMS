# InventoryMS development instructions

Work on the requested scope using normal development and review. Inspect actual source and tests, preserve unrelated work and verify the affected behavior. Use real PostgreSQL and browser checks for changes that require them. Report failures and unverified behavior accurately.

Record material architecture and security changes in an ADR. Preserve legacy capabilities, attribution, historical specifications, evidence and signed decisions. The IMS-DEK phase files document the previous development and release process. Ordinary development does not require reopening a phase, passing a phase preflight or fabricating an approval. A change does not inherit historical production approval.

Keep credentials and raw logs out of Git. Use least-privilege database access and disposable databases for tests. Obtain explicit authorization and verify recovery before destructive database work or production cutovers. Do not introduce paid services, fake production data or autonomous ordering.
