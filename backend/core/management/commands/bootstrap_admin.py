import os

from django.core.management.base import BaseCommand, CommandError

from core.models import User


class Command(BaseCommand):
    help = "Create the initial Django admin from one-time environment secrets."

    def handle(self, *args, **options):
        email = os.getenv("DJANGO_ADMIN_EMAIL", "").strip().lower()
        password = os.getenv("DJANGO_ADMIN_PASSWORD", "")
        first_name = os.getenv("DJANGO_ADMIN_FIRST_NAME", "Admin").strip()[:60] or "Admin"
        if not email or not password:
            raise CommandError("Set DJANGO_ADMIN_EMAIL and DJANGO_ADMIN_PASSWORD through a secret manager.")
        existing = User.objects.filter(email=email).first()
        if existing:
            if existing.is_superuser:
                self.stdout.write(self.style.SUCCESS("The requested superuser already exists; no changes made."))
                return
            raise CommandError("That account already exists without admin access. Promote it manually after verifying ownership.")
        user = User.objects.create_superuser(email=email, password=password, first_name=first_name)
        self.stdout.write(self.style.SUCCESS(f"Created Django admin account {user.email}. Remove the bootstrap secret after this one-time command."))
