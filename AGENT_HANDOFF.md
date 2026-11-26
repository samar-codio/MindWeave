# MindWeave agent handoff

## Current state

Greenfield implementation started from `Fullplan.md`. Phase 0 foundations and an offline-first vertical slice are implemented in the `backend` and `frontend` directories. Do not assume AI credentials or PostgreSQL are available: local development defaults to SQLite and `LLM_PROVIDER=offline`.

On this machine ports 8000 and 8001 may be occupied by other Django processes, so the local MindWeave backend should use port 8007. Vite proxies `/api` to 8007.

## Run and verify

```bash
cp .env.example .env
python3 -m venv backend/.venv
backend/.venv/bin/pip install -r backend/requirements.txt
cd backend && python manage.py migrate && python manage.py seed_demo && python manage.py test
cd .. && ./scripts/verify.sh
```

## Product rules to preserve

- The scheduler is deterministic and must not import Django or call an LLM.
- AI and coach actions create proposals; only proposal acceptance changes the plan.
- Every queryset is user-scoped.
- The offline provider must keep the demo usable without network access.
- Never commit `.env`, credentials, or demo secrets.

## Next work

1. Expand onboarding question scoring and profile update validation.
2. Add full proposal fingerprint/stale-accept handling and check-in adaptation history.
3. Add the remaining planner, coach, insights, and Persona Lens endpoints from `Fullplan.md`.
4. Connect the React routes to the API and add calendar/lens screens.
5. Replace SQLite with PostgreSQL in production and add the exclusion constraint migration.

## Important implementation note

The plan specifies Django 6.1, but this machine currently has Python 3.12 and Django 4.2. The requirements pin a compatible Django 4.2 baseline so the project can run now; upgrade once the target Django release is available.

