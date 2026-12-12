# Status (update at the end of every session)

## Verified done
- main is in sync with origin, CI green: cc13cdf
- Local tests: 23 passing
- Curriculum seeding: `resources/curriculum.py` + `seed_curriculum` command + migration 0005 (46 CS&AI courses, all 8 semesters; legacy `resources_subject.program_id` drift removed from dev DB after pg_dump backup)
- Pruned 33 non-curriculum CS&AI subjects (`seed_curriculum --prune`), re-filing 13 resources onto matching curriculum subjects first
- RAG chat interface: `/chat/` page + `/chat/api/` JSON endpoint (`chat`, `chat_api` views), `ask_ai_service()` client to FastAPI `/rag`, citation chips linked to resources, conversation history forwarded to the AI service (`SearchQuery.history`)
- Auth revamp: `LoginForm`/`SignUpForm` (Bootstrap widgets, required unique email, institute + semester selects), safe `next` redirects, login lockout after 5 failed attempts, password visibility toggle, redirect authenticated users away from login/signup
- Home page is AI-learning-first: "Ask AI" hero box (GET to `/chat/?q=`), AI-Powered Learning section; chat page pre-fills the question (truncated to 1000 chars)
- Google sign-in: hand-rolled OAuth 2.0/OIDC flow (`google_login`, `google_callback`), `User.google_sub` (migration 0006), state CSRF protection, verified-email requirement, account linking by email, safe `next`; button hidden unless `GOOGLE_CLIENT_ID`/`GOOGLE_CLIENT_SECRET` are set
- RAG quality: sentence/paragraph-aware chunking, per-chunk distance filtering, near-duplicate suppression, hybrid lexical+semantic re-ranking, page metadata and context budget in prompts, invalid `[Resource: N]` markers stripped from answers, history-aware query rewriting for follow-ups (56 AI-service tests passing)
- Fixed NoReverseMatch on `/resource/<pk>/`: restored `resource_assistant` as a per-resource AI study assistant scoped through the RAG `resource_id` filter
- Security remediation: upgraded to django 5.2.17 / pillow 13.0.0 / pypdf 6.21.4 / sqlparse 0.6.0 (pip-audit now clean), regenerated requirements.txt, documented localhost-only AI service launch, per-IP rate limits on chat/search, `*.dump` gitignored
- Fixed duplicate semester filter buttons on `/type/<slug>/`: the view now passes unique semester numbers (`values_list('number').distinct()`) instead of every program's Semester rows; invalid `?semester=` values fall back to All Semesters
- Multi-step resource browsing: `/type/<slug>/` requires `?institution=<code>` (selection grid otherwise), filters resources and semester buttons by institute, adds breadcrumb + Change Institution, preserves institution across resource types and pagination
- HyDE retrieval (`_hypothetical_answer` + `_retrieval_text`, `AI_HYDE_ENABLED`) and contextual chunk enrichment (`_context_prefix` prepends semester/subject/type to every embedded chunk) - 64 AI-service tests passing
- AI service URL is now the `AI_SERVICE_URL` setting (default `http://127.0.0.1:8002`) used by services.py and signals.py; clearer offline messages/logging; chat suggestions send immediately with an enriched typing indicator; citation markers normalized (`[Resource: 33, Chunk: 0]` → `[Resource: 33]`); verified end-to-end against FastAPI on 8002
- Fixed vector-store sync in `resources/signals.py`: ingest now posts the PDF as multipart (was JSON → 422, nothing ever indexed), deleted resources are removed from ChromaDB (`post_delete`), and signals are skipped under `manage.py test` (`settings.TESTING`); removed 2,845 orphaned chunks of a deleted resource
- Fixed RAG retrieval after HyDE: searches both the standalone query and the hypothetical answer and merges results (`_retrieval_queries`, `_retrieve_many`), so a drifting HyDE draft cannot hide good matches; added threshold/retrieval logs. Root cause of the "Statistics Assignment I" assistant refusal (chunks were indexed; the AI-draft query scored 1.83+ vs threshold 1.5)
- Suggested questions (Upgrade 4): FastAPI `/suggest` endpoint, `Resource.suggested_questions` JSON field (migration 0006), generated on upload via the signal, backfilled for indexed resources, and rendered as clickable chips in the study assistant
- Defense prep: production HTTPS hardening in settings (`if not DEBUG and not TESTING`: SSL redirect, secure cookies, HSTS, proxy header), `docs/DEMO_SCRIPT.md` 3-minute demo script, README start commands for Ollama + FastAPI (8002) + Django (8001)
- AI assistant debugging: distance scores logged before threshold filtering, `GET /resources/{id}/chunks` + `check_ingestion` command, Django RAG timeout raised to 300s, default `AI_DISTANCE_THRESHOLD` 2.0 (relevant chunks scored 1.5-1.8), degenerate HyDE drafts discarded (looping/meta-talk guard)
- Admin moderation: `User.Role.ADMIN` synced from `is_superuser`/`is_staff` in `User.save()` (migration 0007 backfills existing users); `Resource` admin actions to approve/reject selected resources
- uv uses Python 3.12 in .venv
- VS Code interpreter set to .venv (3.12)
- ENVIRONMENT/DEBUG parse correctly: 'development' 'True' True
- Local secrets: app connects as `merouni_dev`; old root password rejected; grants scoped to `csai_resources` and `test_csai_resources`
- New SECRET_KEY in use (67 chars)

## Open
- V2-001: write 4 failing tests for ResourceMetadata, then the model

## Next action
- Check what the agent left in the repo (git status), then write the 4 tests

## Parked (time-sensitive)
- Domain/hosting lapsed: first step is back up DB + media

## Gotchas
- VS Code must use .venv (3.12)
- Never use PowerShell > to write config files (UTF-16)
- .env lives beside settings.py (merouni/merouni/)