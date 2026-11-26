# Deploy MindWeave on Google Cloud and Firebase

## Architecture

- Firebase Hosting serves `frontend/dist` over HTTPS.
- Hosting rewrites `/api`, `/admin`, and `/static` to the Django service `mindweave-api` on Cloud Run. This keeps browser API and CSRF requests same-origin.
- Cloud Run connects to Cloud SQL for PostgreSQL through its managed Unix socket.
- Secret Manager holds Django, database, and one-time admin passwords. Cloud Run uses its service identity for Vertex AI; do not upload ADC files or service-account keys.

## Before deploying

This project is set to Google Cloud project `mindwease` and region `asia-south1`. Confirm the project is the one you intend to use:

```bash
gcloud config set project mindwease
gcloud config get-value project
```

Firebase Hosting with a Cloud Run rewrite requires a Firebase project linked to Cloud Billing (Blaze). Cloud SQL is a continuously billable service, even when the app is idle; check the current [Cloud SQL pricing](https://cloud.google.com/sql/pricing) and set a budget alert before creating it. The one-time $5 credit may not cover a persistent database. Firebase Hosting is the static frontend; it cannot run this Django API by itself. [Firebase’s Cloud Run integration](https://firebase.google.com/docs/hosting/cloud-run) documents the rewrite setup.

Enable the required APIs:

```bash
gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com sqladmin.googleapis.com secretmanager.googleapis.com aiplatform.googleapis.com
```

Install the Firebase CLI if needed, and sign in:

```bash
npm install -g firebase-tools
firebase login
firebase projects:list
```

In Firebase Console, add Firebase to the existing `mindwease` project and enable Hosting. Select the Blaze plan to use the Cloud Run rewrite. Keep the project ID `mindwease`.

## Create persistent database and secrets

In Google Cloud Console, create a **Cloud SQL for PostgreSQL** instance in `asia-south1`, then create a database named `mindweave` and a dedicated database user named `mindweave_app`. Save the database user's password in Secret Manager as `mindweave-db-password`. Choose the smallest configuration that meets your needs after checking the price; the database remains billable until you stop or delete it.

Create the Django signing key and add each value to Secret Manager. These commands prompt for the value without putting it in shell history:

```bash
python3 -c 'import secrets; print(secrets.token_urlsafe(64))' | gcloud secrets create mindweave-django-secret --data-file=-
read -rsp 'Database password: ' DB_SECRET; echo
printf %s "$DB_SECRET" | gcloud secrets create mindweave-db-password --data-file=-
unset DB_SECRET
```

Grant the Cloud Run runtime service identity access to those secrets, the Cloud SQL instance, and Vertex AI. Use the dedicated runtime service account in IAM; do not use a downloaded key. For Vertex, grant `roles/aiplatform.user` if you want Gemini enabled.

## Build and deploy the Django API

Create an Artifact Registry Docker repository and build the checked-in production image:

```bash
gcloud artifacts repositories create mindweave --repository-format=docker --location=asia-south1
gcloud builds submit --tag asia-south1-docker.pkg.dev/mindwease/mindweave/backend:latest
```

Use the Cloud SQL **instance connection name** shown in the console, in the format `mindwease:asia-south1:INSTANCE_NAME`:

```bash
gcloud run deploy mindweave-api \
  --image asia-south1-docker.pkg.dev/mindwease/mindweave/backend:latest \
  --region asia-south1 --allow-unauthenticated \
  --add-cloudsql-instances mindwease:asia-south1:INSTANCE_NAME \
  --set-env-vars DJANGO_SETTINGS_MODULE=config.settings.prod,DB_NAME=mindweave,DB_USER=mindweave_app,DB_HOST=/cloudsql/mindwease:asia-south1:INSTANCE_NAME,DB_PORT=5432,DJANGO_ALLOWED_HOSTS=localhost,DJANGO_CSRF_TRUSTED_ORIGINS=https://localhost,LLM_PROVIDER=vertex,GOOGLE_CLOUD_PROJECT=mindwease,GOOGLE_CLOUD_LOCATION=global,LLM_MODEL=gemini-3.8-flash \
  --set-secrets DJANGO_SECRET_KEY=mindweave-django-secret:latest,DB_PASSWORD=mindweave-db-password:latest
```

Cloud Run must be publicly invokable because Firebase forwards browser requests to it; Django still requires a signed-in user for app data. The command sets temporary host values so the service can start. After Firebase Hosting is initialized, update `DJANGO_ALLOWED_HOSTS` and `DJANGO_CSRF_TRUSTED_ORIGINS` to the actual `*.web.app` and `*.firebaseapp.com` domains and the Cloud Run `*.run.app` hostname. Do not leave `localhost` as the only production host.

Create and execute a one-time Cloud Run Job for migrations, using the same image, Cloud SQL connection, runtime service account, and Django/database environment above. Set the job command to `python manage.py migrate --noinput`. Do not run migrations independently in every web-server startup.

Create the initial production admin through a separate one-time Cloud Run Job with command `python manage.py bootstrap_admin`. Give that job `DJANGO_ADMIN_EMAIL`, `DJANGO_ADMIN_FIRST_NAME`, and `DJANGO_ADMIN_PASSWORD` through Secret Manager, execute it once, then remove the admin-password secret binding. The local development admin is not copied into Cloud SQL. Never add its password to this repository or a normal environment variable in a committed file.

## Deploy Firebase Hosting

Initialize Hosting in the repository root, select the existing `mindwease` project, and use the checked-in `firebase.json` settings. Do not overwrite that file during initialization.

```bash
cd frontend
npm ci
npm run typecheck
npm run build
cd ..
firebase deploy --only hosting --project mindwease
```

The rewrite targets Cloud Run service `mindweave-api` in `asia-south1`. Open the Firebase URL, create a normal user, and check sign-in, goal creation, a plan discussion, feedback submission, and `/admin/`. Use a non-admin account for the product demo.

## Before sharing the URL

- Confirm Cloud Run is using `config.settings.prod`, PostgreSQL, and Secret Manager values; verify `DEBUG=False`.
- Apply migrations and create the production admin once. Admin login is at `/admin/` on your Firebase domain.
- Verify the actual Firebase and Cloud Run hostnames are in `DJANGO_ALLOWED_HOSTS` and Firebase origins are in `DJANGO_CSRF_TRUSTED_ORIGINS`.
- Confirm Cloud Run's service account has only required access, with `roles/cloudsql.client`, `roles/secretmanager.secretAccessor`, and (if enabled) `roles/aiplatform.user`.
- Set billing alerts. Review Cloud SQL backup and retention settings.
- Deploy source changes from a repository whose GitHub account has write access. Firebase and Cloud Run deployment do not depend on GitHub once the source is available locally.

Google’s [Django on Cloud Run guide](https://docs.cloud.google.com/python/django/run) covers the managed database and secret integration.
