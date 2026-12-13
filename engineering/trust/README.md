# Human gate attestations

This directory intentionally contains no trusted key. A real owner or independent reviewer must provision a public SSH signing key through protected review. Keep the private key outside agent access, preferably on separate hardware or a hardware-backed authenticator. Do not generate or store it in this repository, .ims-dek, CI jobs that run untrusted code, or a local environment the agent can read.

The allowed_signers file uses the OpenSSH allowed signers format: reviewer principal followed by the public key. The principal must match the reviewer field in the attestation. Changing this file changes the policy fingerprint and invalidates all prior authorizations.

After a clean verify run for a human-required gate, the human reviewer inspects the exact report and required evidence, then creates a JSON file with phase, commit, report_sha256, reviewer, review_ref and decisions. Every decision ID in the report must appear with value approved. The review_ref must point to an actual external review record. Sign the exact JSON bytes with ssh-keygen -Y sign, using namespace ims-dek-gate. Import the JSON and its adjacent .sig using gate.py human-accept --phase NN --attestation PATH. The CLI checks the trusted key, signature, report hash, commit, decision IDs and evidence again. It never accepts a typed reviewer name as proof.

The unit tests create disposable synthetic keys and attestations in temporary Git repositories. Those keys cannot authorize this repository.
