# MindWeave

**A personal planning agent that turns your goals into workable steps, fits them around your day, and learns from your check-ins.**

## Run locally

```bash
cp .env.example .env
python3 -m venv backend/.venv
backend/.venv/bin/pip install -r backend/requirements.txt
backend/.venv/bin/python backend/manage.py migrate
backend/.venv/bin/python backend/manage.py runserver 127.0.0.1:8007
```

In another terminal:

```bash
cd frontend
npm ci
npm run dev
```

Open the URL Vite prints, usually <http://localhost:5173>. The frontend proxies `/api` to Django on port `8007`. Local planning works without an AI key.

## Deploy

MindWeave uses **Firebase Hosting** for the React app, **Cloud Run** for Django, **Cloud SQL for PostgreSQL** for persistent production data, and Secret Manager for credentials. Follow [DEPLOYMENT.md](DEPLOYMENT.md) before creating billable resources.

## Security

Never commit `.env`, database files, cloud credentials, or service account keys. Production must use HTTPS, PostgreSQL, a private runtime service identity, and secrets from Google Secret Manager. User plans and feedback are account-scoped; Django admin access is restricted to staff accounts.
