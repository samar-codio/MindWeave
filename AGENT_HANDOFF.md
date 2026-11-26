# MindWeave agent handoff

## Current state

Greenfield implementation started from `Fullplan.md`. Phase 0 foundations and an offline-first vertical slice are implemented in the `backend` and `frontend` directories. Do not assume AI credentials or PostgreSQL are available: local development defaults to SQLite and `LLM_PROVIDER=offline`.

On this machine ports 8000 and 8001 may be occupied by other Django processes, so the local MindWeave backend should use port 8007. Vite proxies `/api` to 8007.

## Run and verify

```bash
cp .env.example .env
python3 -m venv backend/.venv
backend/.venv/bin/pip install -r backend/requirements.txt
cd backend && .venv/bin/python manage.py migrate && .venv/bin/python manage.py seed_demo && .venv/bin/python manage.py test
cd ../frontend && npm ci && npm run dev
```

## Product rules to preserve

- The scheduler is deterministic and must not import Django or call an LLM.
- AI and coach actions create proposals; only proposal acceptance changes the plan.
- Every queryset is user-scoped.
- The offline provider must keep the demo usable without network access.
- Never commit `.env`, credentials, or demo secrets.

## Current milestone: first-run reflection + Mind Map

- Registration remains intentionally short. After sign-up, the user completes a one-question-at-a-time, 20-item reflection across energy, focus, structure, support, people, learning, pressure, motivation, environment, strengths, and growth.
- Answers are validated against the server-owned option set and stored in `MindProfile.reflection_answers`; derived planning preferences are saved alongside them. Migration `0004_mindprofile_reflection_answers` adds the JSON field.
- The new `Mind Map` route (`#map`) calls `GET /api/v1/profile/mind-map/`. Its six selectable branches surface rhythm, focus, social/learning preferences, self-described pressure/recovery patterns, strengths/motivation, and a practical growth experiment. Its “Update my reflection” action lets a user revisit answers and returns them to the refreshed map.
- Check-ins on Today now ask completion, optional blocker, and energy (1–5). Deterministic evidence rules can adjust focus duration, future task-size cap, or recovery buffer; each adjustment records its check-in evidence and is visible/undoable in `Your Mind`.
- New proposals store a state fingerprint. Acceptance locks and checks the proposal, rejects stale state with 409, expires old proposals with 410, and avoids creating duplicate planned blocks when a schedule is unchanged.
- Apply migrations `0004_mindprofile_reflection_answers` and `0005_adaptations_and_proposal_fingerprints` before using this work. The frontend now exposes useful API error text; the old onboarding generic error could mask a missing migration as “answer every question.”
- Auth submission now has timeout/network handling and field-specific signup feedback. Login/profile recovery creates a missing `MindProfile` for legacy accounts. Onboarding load/save failures no longer leave an indefinite spinner.
- Latest local verification: migrations applied; `manage.py check` clean; `makemigrations --check --dry-run` reports no model drift; 8 Django tests pass; frontend TypeScript check and production build pass. Local backend and Vite are responding at `127.0.0.1:8007` and `127.0.0.1:5174`.
- Personality-style letters are explicitly framed as playful shorthand, not a diagnostic or the planner's decision engine. Emotional patterns are self-report, not emotion scores. Users can revise their perspective at any time from the map.
- Question wording is original and preference-oriented. Public-domain item pools such as IPIP informed the general care taken around non-proprietary item use; this is not a validated psychometric assessment. Do not present it as one.
- `Mind Map` now includes an eight-axis descriptive planning radar (scores are not rankings/diagnoses); `Proof of impact` compares triggering check-ins with later non-temporary check-ins. Session reflections can flag an unusual week so those records are excluded from adaptation evidence (migration `0006_checkin_temporary_pattern`).
- The demo seed now resets only Ayesha and Hamza, fills current sessions, a 14-session baseline, and three later follow-ups; it runs the actual adaptation rules to create visible learning and before/after impact on first login. It refuses to run outside `DEBUG=True`. Dev sign-in has one-click persona entry; default local password is `demo-password-123`.
- Latest verification after the demo-readiness pass: 12 backend tests; `manage.py check`; `makemigrations --check --dry-run`; frontend `npm run typecheck` and `npm run build`; `git diff --check`. Local seed was refreshed and login, dashboard, impact, Vite, and API proxy smoke checks returned 200.
- Google-only AI integration uses `google-genai==3.6.1`, Agent Platform (Vertex AI) and ADC. Root `.env` is Git-ignored and loaded by Django. Local project `mindwease` is configured with `LLM_PROVIDER=vertex`; `manage.py llm_check --live` passed after setting Gemini 3.8 Flash to low thinking for reliable schema output. The call is billable. Goal drafts now receive the user’s details plus a compact, explainable Mind context (onboarding choices, additional scenarios, non-temporary check-ins, and active adaptations); draft cards show what profile signals were used and a fit reason for every task. Users can refine the prompt and regenerate before approval. Coach is open-topic, includes recent chat and relevant profile context with an explicit Google data disclosure, and does not inspect or change tasks. The app remains approval-gated for plan changes.
- Calendar is a month grid with month navigation, per-task color markers and selected-day session details. `BlockViewSet` accepts a `month=YYYY-MM` query, scoped to the signed-in user.
- Latest interaction pass: added visible spinning/working states and an arrival animation for AI drafts; the Today sidebar now includes Proof of impact, Coach, and Profile and removes link underlines. Coach is now open-topic and uses recent chat plus relevant profile/check-in patterns without reading the schedule or auto-proposing task changes. The `Your Mind` page has five optional scenario reflections stored in the existing `reflection_answers` JSON field; onboarding edits preserve these. Goal details and the profile context now shape each draft; task cards show a per-task fit explanation and an `Edit prompt` action regenerates the draft before approval. Google data disclosures were updated.
- Latest design pass: removed Persona Lens and Proof of impact from reachable UI routes/nav; the app now uses a shared six-link slim sidebar with no footer text and a mobile horizontal top navigation. Added 25 evidence-informed, original scenario questions in five new topics alongside the existing five (plus the original onboarding 20); quiz progress saves to `reflection_answers.additional_scenarios` without schema changes. Sources used for question themes include self-concordant goals, if–then planning, habit cues, and time-management/wellbeing research; questions are explicitly not a validated psychometric test. Today now shows five original profile-tailored reminders, deterministically rotated daily with previous/next controls. Added a simple woven SVG brand mark for the app and favicon, plus a persisted light/dark toggle using a restrained charcoal, warm-gray, and muted indigo palette across auth, onboarding, and app pages.
- Latest product pass: frontend `npm run typecheck` and production build pass; Django `manage.py check` is clean. No test suite was run in this pass; the user wants to do end-to-end testing at the end.
- Plans workspace: sidebar `Plans` lists goals and opens goal-specific detail pages with plan steps, sessions, and persistent per-goal conversation. `PlanMessage` stores chat history. Plan edits are proposals; approve/decline cards persist across reloads, and approval applies validated task edits or moves an unlocked future session after checking conflicts. Goal/task/session ownership is checked server-side; Today and Calendar read the same records. Blocks support `?goal=<id>`. Plan pages show useful loading errors and render the goal before slower session/chat data finishes loading.
- New goal voice input records up to 90 seconds in the browser and sends audio to the existing Gemini model through Vertex AI. Gemini extracts a concise English topic plus the fuller situation/constraints, including when the speaker uses another language; the user can review/edit before creating the goal. Audio bytes are not stored. Uses the existing Vertex AI API/ADC setup; no separate Speech-to-Text API is required. Request is capped at about 1.4 MB audio.
- Schedule proposals now have a schedule-only prompt editor. Vertex may shift proposed times while preserving task IDs and session durations; backend validates future range, overlap, and external-plan conflicts before making a replacement proposal. Approval remains required.
- Today no longer shows the greeting header or the large “Your threads / Make progress…” hero. A large, profile-ordered historical quote banner now leads the page; its source link and extra explanatory copy are removed to keep the UI calm. A shared floating plus button stays at the bottom right on every authenticated tab and opens the new-goal flow.
- Plan detail lookup was corrected for Django’s integer primary keys: frontend IDs accept strings or numbers and compare through `String(id)`. Plan detail fetches the account-scoped goal directly from `/api/v1/goals/<id>/` and reports real loading errors rather than incorrectly showing “Plan not found”.
- Coach now has a separately scrolling conversation area and a composer pinned to the bottom of its viewport, including on mobile layouts.
- Latest UI checks: `npm run typecheck`, `npm run build`, Django `manage.py check`, migration drift check, and `git diff --check` pass. The user wants to defer end-to-end testing until the demo pass.
- Migration `0007_planmessage` adds conversation storage; migration `0008_alter_goal_why` raises goal details capacity to 3,000 characters. Apply migrations before using the updated goal form/plan chat.
- Latest checks after this interaction pass: frontend typecheck and Vite production build pass; Django system check and migration drift check pass; `git diff --check` passes. The test suite remains deferred per the user's end-of-project test preference. No real voice recording was sent to Vertex during implementation.

## Next work

1. Add schedule-prompt refinement for the schedule proposal; task-draft prompt refinement is available and plan chat can already adjust a specific future session.
2. Finish scheduler coverage for existing blocks, commitments, and full daylight/energy windows; the current deterministic engine is intentionally a compact offline slice.
3. Add remaining planner capabilities from `Fullplan.md` (notably streaks, richer blocker actions, and calendar day/week views).
4. Complete the end-of-project demo/test pass; this user explicitly wants to defer manual testing until then.
5. Replace SQLite with PostgreSQL in production and add the exclusion constraint migration.

## Important implementation note

The plan specifies Django 6.1, but this machine currently has Python 3.12 and Django 4.2. The requirements pin a compatible Django 4.2 baseline so the project can run now; upgrade once the target Django release is available.

