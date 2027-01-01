# Authenticated evidence (optional)

Use `authenticate_evidence(bundle.to_dict(), key=key, source_id="local")` and `verify_authenticated_evidence(envelope, key=key, expected_source_id="local")`. Provision a random key of at least 32 bytes externally. Never commit keys. Existing SHA-256 fingerprints remain compatible but are not authentication. HMAC authenticates possession of a shared secret, not individual identity or non-repudiation. It does not prevent replay or establish factual correctness. Key lifecycle and independent security review remain separate work.
