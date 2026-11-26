# MindWeave

MindWeave is an offline-first planner that learns how a person works, turns goals into realistic sessions, explains every scheduling decision, and adapts from check-ins.

## Quick start

```bash
cp .env.example .env
python3 -m venv backend/.venv
backend/.venv/bin/pip install -r backend/requirements.txt
cd backend
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

The API is available at `http://127.0.0.1:8000/api/v1/`. The default provider is deterministic offline mode; no AI key is required.

See [Fullplan.md](Fullplan.md) for the product and architecture specification. The active handoff is in [AGENT_HANDOFF.md](AGENT_HANDOFF.md).

