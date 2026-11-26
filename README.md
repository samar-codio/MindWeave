# MindWeave

MindWeave is an offline-first planner that learns how a person works, turns goals into realistic sessions, explains every scheduling decision, and adapts from check-ins.

## Quick start

```bash
cp .env.example .env
python3 -m venv backend/.venv
backend/.venv/bin/pip install -r backend/requirements.txt
cd backend
.venv/bin/python manage.py migrate
.venv/bin/python manage.py seed_demo
.venv/bin/python manage.py runserver 127.0.0.1:8007
```

The API is available at `http://127.0.0.1:8007/api/v1/`. The default provider is deterministic offline mode; no AI key is required.

For a short demo, `seed_demo` resets only the two local demo accounts and creates current sessions, a 14-session baseline, genuine adaptations, and three post-adaptation follow-ups for the impact comparison. In development mode, the sign-in page offers **Explore as Ayesha** and **Explore as Hamza**. Their local demo password is `demo-password-123`; do not reuse it outside this disposable demo setup. The seed command refuses to run when `DEBUG=False`.

In a second terminal, start the frontend with `cd frontend && npm run dev`. Open the URL Vite prints (typically `http://localhost:5173`; it may choose `5174` if `5173` is occupied). Its `/api` requests are proxied to the backend on `8007`.

See [Fullplan.md](Fullplan.md) for the product and architecture specification. The active handoff is in [AGENT_HANDOFF.md](AGENT_HANDOFF.md).

## Optional Google AI integration (Vertex AI)

MindWeave can use Gemini through your Google Cloud project. It sends the coach message and chosen coaching tone for a reply, or the goal title/category to draft steps; it does not send your account identity, saved “why,” profile history, or schedule. The model cannot write to the database: the app validates its output and keeps its existing approval/fallback flow.

1. In Google Cloud Console, select or create a project, link the billing account that owns your credit, enable **Vertex AI API**, and verify on the Credits page that the credit is eligible for the Vertex AI/Agent Platform service. The screenshot’s “Any service” scope suggests broad eligibility, but confirm the credit is still available and not expired before use.
2. Set a project-and-service spend cap for Vertex AI/Agent Platform. Google notes that billing reporting can lag, so a cap is not an exact hard stop.
3. Install the [Google Cloud CLI](https://docs.cloud.google.com/sdk/docs/install-sdk) if needed. This project uses Application Default Credentials rather than storing a service-account key:

   ```bash
   gcloud init
   gcloud auth application-default login
   gcloud config set project YOUR_PROJECT_ID
   gcloud auth application-default set-quota-project YOUR_PROJECT_ID
   ```

4. In the root `.env`, set `LLM_PROVIDER=vertex`, `GOOGLE_CLOUD_PROJECT=YOUR_PROJECT_ID`, `GOOGLE_CLOUD_LOCATION=global`, and `LLM_MODEL=gemini-3.8-flash`. `.env` is loaded by Django and ignored by Git. Never paste credentials into chat or commit them.
5. Install backend dependencies with `backend/.venv/bin/pip install -r backend/requirements.txt`, then restart Django. Run `backend/.venv/bin/python backend/manage.py llm_check` to check configuration/ADC without generating text. Only run with `--live` after confirming billing/spend controls; it sends one tiny billable request. The configured default is 20 calls/day per local Django process, and the app falls back to offline rules if Vertex is unavailable. The process-local limit resets if Django restarts, so use Google Cloud's spend cap as the billing control.

