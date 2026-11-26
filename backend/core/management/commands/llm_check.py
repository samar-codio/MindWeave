from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from core.ai_provider import VertexUnavailable, active_provider, generate_json


class Command(BaseCommand):
    help = "Check Google Vertex AI configuration; --live sends one tiny billable test request."

    def add_arguments(self, parser):
        parser.add_argument("--live", action="store_true", help="Send a minimal generation request to Vertex AI.")

    def handle(self, *args, **options):
        if active_provider() != "vertex":
            raise CommandError("Vertex is not configured. Set LLM_PROVIDER=vertex and GOOGLE_CLOUD_PROJECT in the root .env.")
        try:
            import google.auth
            credentials, detected_project = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
        except Exception as exc:
            raise CommandError("Google Application Default Credentials not found. Run `gcloud auth application-default login` first.") from exc

        self.stdout.write(f"Provider: Vertex AI\nModel: {settings.LLM_MODEL}\nProject: {settings.GOOGLE_CLOUD_PROJECT}\nLocation: {settings.GOOGLE_CLOUD_LOCATION}\nADC: available" + (f" (credential project: {detected_project})" if detected_project else ""))
        if not options["live"]:
            self.stdout.write(self.style.WARNING("Configuration check only; no model request was sent. Add --live only after confirming the project's billing/spend cap."))
            return
        try:
            result = generate_json(
                system="Return the requested JSON only.",
                prompt="Connectivity check. Return {\"ok\": true}.",
                schema={"type":"object","properties":{"ok":{"type":"boolean"}},"required":["ok"],"additionalProperties":False},
                # Gemini 3.x may spend some output budget on internal reasoning
                # before returning even a tiny structured response.
                max_output_tokens=128,
            )
        except VertexUnavailable as exc:
            raise CommandError("Vertex request failed. Check project billing, Vertex AI API enablement, IAM permission, model access, and region.") from exc
        if result.get("ok") is not True:
            raise CommandError("Vertex answered, but its structured response did not validate.")
        self.stdout.write(self.style.SUCCESS("Live Vertex AI check passed."))
