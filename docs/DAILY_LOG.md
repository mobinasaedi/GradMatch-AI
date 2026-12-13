# Daily Log

Format: date, what was done, what is next, blockers/decisions.

## 2026-11-07 (Day 1)

**Done**
- Reconciled the two scope documents: the *research design* (dataset, RQs, gold standard) is kept under `research/`; the *MVP scope* (resume -> top-10 professors -> manual email tracking, no paid services) drives the code.
- Backend (FastAPI): resume parsing (PDF/DOCX), rule-based profile extraction, OpenAlex client with retries/batching, discovery + caching, hybrid explainable matcher, official-page email lookup (SSRF-safe, never guesses), manual outreach tracking, template email draft.
- Frontend (React/Vite): upload -> profile review -> country/university selection -> top-10 with evidence -> tracker with chart.
- 32 backend tests (mocked OpenAlex), ruff clean, frontend production build OK.
- Docs: README, SRS v1 (MVP), architecture, roadmap.

**Decisions**
- OpenAlex now requires a free API key for real use -> `OPENALEX_API_KEY`, caching and per-run university cap to protect credits.
- `/authors?search=` only searches names, so discovery is works-first: search works by topic within an institution, then score authors by position.
- Institution IDs are resolved by name unless pinned in `universities.json` (pin them in Phase 0).

**Next**
- Phase 0 in `ROADMAP.md`: verify against the live API, pin institution IDs, run a real end-to-end search.

**Blockers / risks**
- Live OpenAlex behaviour not yet verified.
- Non-faculty authors may appear in results until the Phase 1 heuristics are in.

## 2026-12-12 (Day 2: n8n + new theme)

**Done**
- Re-based on the GitHub repo (v0.2: auth, demo mode, analytics) instead of the original zip.
- n8n integration (webhooks only): `services/n8n.py`, `POST /api/outreach/{id}/send-email`, best-effort Google Sheets mirroring for `user_registered`, `profile_saved`, `email_sent` (allow-listed columns).
- Two importable workflows (`n8n/workflows/`), header CSVs for the three sheet tabs (`n8n/sheets/`), `n8n` service in docker-compose, `.env.example` entries, Persian setup guide.
- 8 new tests (50 total, mocked webhooks). UI recoloured to white / navy / orange / gray; draft modal is editable and has a "Send email" button.

**Not verified**
- The workflow JSON files were not executed inside a real n8n instance (n8n could not be installed in the authoring sandbox). Import them, re-select credentials, and test once (see `docs/N8N_SETUP_FA.md`).
- Google Sheets append needs your own Google OAuth credential.

**Next**
- Run the n8n workflows end to end; fix any node-version differences.
- Phase 0 / Phase 1 items in `ROADMAP.md`.
