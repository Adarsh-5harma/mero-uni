# Status

## Current state - cleaned, tested, ready for final deployment

- **Repository cleaned:** the legacy `ai_learning` app and its orphaned `templates/ai_learning/` are gone; `ai_service/` is a flat, non-packaged workspace member (no `src/`, no stale `.pth`). No dangling `ai_learning` URL references remain.
- **Tests:** **118 Django tests + 76 AI-service tests passing** (`manage.py test`, `pytest ai_service/tests`).
- **Security:** `pip-audit` clean; production HTTPS hardening in `merouni/settings.py` under `if not DEBUG and not TESTING` (SSL redirect, secure cookies, HSTS, proxy header); `manage.py check --deploy` clean apart from the intentional HSTS-preload warning.
- **RAG pipeline:** grounded answers with validated citations, contextual chunk enrichment, hybrid retrieval + re-ranking, HyDE with multi-query merge, history-aware query rewriting, per-resource scoping, suggested questions, per-IP rate limits.
- **Platform:** institute → program → semester → subject browsing, seeded CS&AI curriculum (`seed_curriculum`), moderated uploads, revamped auth + optional Google sign-in, admin approve/reject actions and ADMIN role sync.
- **Docs:** `README.md` (full-stack start commands), `docs/DEMO_SCRIPT.md`, `ai_service/README.md`, API and configuration tables.

## Before going public

- Set production values in `.env`: `SECRET_KEY`, `DATABASE_URL`, `ALLOWED_HOSTS`, `AI_SERVICE_URL`, and Google OAuth credentials if used.
- Keep the AI service bound to `127.0.0.1` (it has no authentication).
- Make sure the domain/hosting is active and CI on `main` is green.

## Known limitations

- Only resources 34-39 are indexed in the vector store; most media files are orphans not linked to Resource rows, so the assistant can only answer from the indexed documents.
- Large PDFs may not finish indexing during upload (the signal's 120 s request timeout); use `python manage.py ingest_resources --resource-id <id>` to backfill.
- OCR for scanned PDFs is not implemented.
- Rate limiting uses LocMemCache (per worker) unless a shared cache (Redis) is configured.

## Gotchas

- VS Code must use `.venv` (3.12)
- Never use PowerShell `>` to write config files (UTF-16)
- `.env` lives beside `settings.py` (`merouni/merouni/`) and in the repo root for the running server
