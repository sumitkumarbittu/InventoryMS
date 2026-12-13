# InventoryMS Development Engineering Kit (IMS-DEK) v1.0

This is a repository overlay, not a completed application. It implements local gate tooling and provides 14 phase specifications, policies and requirements. No credentials or live repo changes are included. All app tests, evidence and CI provisioning must be created during the phases.

## Install

1. Clone InventoryMS locally, inspect `git status` and create a development branch. Inspect this ZIP and merge overlay files into repository root **without blindly overwriting existing AGENTS.md/README/policies**. Retain existing source. Do not copy this kit into IMSWeb. Keep baseline tag/branch as specified in Phase 00.
2. Add `.ims-dek/` to `.gitignore` (local gate reports and approvals). Review and commit kit files. Python 3.10+ and Git required for CLI; project tests later require pytest/Node etc. Run kit self-tests: `python -m unittest discover -s engineering/kit-tests -v`.
3. Start agent with `AGENTS.md` and `engineering/phases/phase-00/SPEC.md`. Run `python scripts/validation/gate.py preflight --phase 00` in clean checkout. This checks initialization only, not the application.
4. Implement phase, create real tests and evidence specified by phase, update requirements references, commit. Run `python scripts/validation/gate.py verify --phase 00`. A missing suite/artifact is intentionally a failure, never a placeholder pass. Gate checks run against clean HEAD, with nonempty JUnit and no required skips; if test modifies tracked source, verification fails.
5. Human reviewer independently checks each semantic criterion and external evidence/CI, approves exact commit in a trusted review, then **human only** records `python scripts/validation/gate.py approve --phase 00 --reviewer 'actual reviewer' --review-ref 'actual protected PR review reference'`. Local CLI does not authenticate reviewer or protect against a malicious repo writer. Never manufacture approval. Use protected branch and CI as described in engineering/ci. Do not enter sample reviewer values as real evidence.
6. `python scripts/validation/gate.py status`; start next phase with `preflight --phase 01`. Previous approvals must exist and point to ancestor commits; prior retained checks rerun. Preserve `.ims-dek/` evidence and approvals securely between machines (copy only from trusted evidence source), do not commit raw logs. Policy digest changes invalidate approvals; reapprove sequentially with real evidence. Keep historical artifacts tracked, with redacted observations. `PROJECT_STATE.json` is initial metadata only; status derived, not a manually edited completion ledger.

The kit is designed to fail closed for unavailable dependencies. Test commands are phase contracts; the actual app must supply them. A passing JUnit report cannot prove adequate test semantics. CI instructions are a template, not a deployed workflow. No source repo audit, migration, app feature, cloud verification or deployment is claimed here.

## Agent kickoff

> Read AGENTS.md, PROJECT_STATE.json, current phase SPEC and gate JSON, relevant policies and requirement IDs. Execute preflight. Work exclusively on Phase 00. Inspect both repositories and synopsis, preserve baseline, record actual evidence and run the specified gate. Do not advance or approve on your own. Report blockers, commands, results and commit. Ask only for essential missing information; document reversible defaults. Never fabricate test or implementation evidence.
