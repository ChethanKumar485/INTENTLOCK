# IntentLock — Cybersecurity & Responsible AI Report

1. **Zero Silent Inventions & Untouched Stage 4 Gate**: `backend/app/pipeline/verification_gate.py` holds `0` modified lines (`git diff` empty). AI candidates cannot bypass verbatim substring verification, exact character offsets, negation blocking, or anti-invention checks.
2. **Untrusted Input & Prompt-Injection Isolation**: Pasted client requests, synced HTML emails (`<script>`, `<iframe>`, hidden CSS elements stripped by `sanitize_email_content`), and uploaded ConflictDNA documents pass Stage 1 injection detection without executing instructions.
3. **Upload & Malware Defense (`conflict_dna.py`)**: Enforces `2 MB` max file size, blocks PE (`MZ`) / ELF executables and NUL-byte disguised files (`HTTP 400`), parses OOXML ZIP archives safely (`word/document.xml`), flags scanned image PDFs cleanly, and encrypts stored document text at rest using AES-256-GCM.
4. **OAuth 2.0 PKCE & Encrypted Credential Vault**:
   - Minimal read-only scopes requested (`gmail.readonly` / `Mail.Read`; optional send requested explicitly with user toggle). Zero email passwords collected.
   - `access_token`, `refresh_token`, email bodies, and document text encrypted via AES-256-GCM (`INTENTLOCK_ENCRYPTION_KEY`) with seamless rotation (`INTENTLOCK_PREVIOUS_ENCRYPTION_KEYS`).
   - Workspace sessions use `HttpOnly`, `SameSite=Lax`, `Secure` (prod) SHA-256 hashed cookies scoping every database query (`WHERE user_id = ?`).
5. **Webhook & Scoped Portal Security**:
   - Gmail Pub/Sub validates OIDC/verification token & mailbox identity; MS Graph validates `clientState` digests via `secrets.compare_digest`.
   - Cron endpoints enforce `Authorization: Bearer <CRON_SECRET>`.
   - Client Sign-Off Portal uses high-entropy tokens stored strictly as SHA-256 digests (`client_access_tokens.token_hash`), optional 6-digit OTP lock, instant revocation, `Referrer-Policy: no-referrer`, and `Cache-Control: no-store`.
6. **Governance & Audit Controls**: Immutable `brief_versions` reject `PUT`/`DELETE` (`409`); FailureLens mitigation closing rejects missing `evidence_ref` (`400`); ProofChain rejects premature `'Accepted'` without verified test + delivery evidence (`409`); secrets never use `VITE_` prefix and are scrubbed from error telemetry (`_redact_secret_text`).
