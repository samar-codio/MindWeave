from datetime import date, timedelta
from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from core.models import MindProfile, Goal, Task

class Command(BaseCommand):
    help = "Create the two labelled demo personas."
    def handle(self, *args, **kwargs):
        User = get_user_model(); password = __import__("os").environ.get("DEMO_PASSWORD", "demo-password-123")
        for email, name, values in [("ayesha@demo.local", "Ayesha", {"type_code":"INFP", "chronotype":"owl", "focus_minutes":25, "start_friction":85, "coaching_style":"gentle", "environment":"noisy"}), ("hamza@demo.local", "Hamza", {"type_code":"ESTJ", "chronotype":"lark", "focus_minutes":60, "start_friction":15, "coaching_style":"strict", "environment":"quiet"})]:
            user, _ = User.objects.get_or_create(email=email, defaults={"first_name": name}); user.first_name = name; user.set_password(password); user.save()
            profile, _ = MindProfile.objects.get_or_create(user=user); [setattr(profile, k, v) for k, v in values.items()]; profile.completed_at = profile.completed_at or __import__("django").utils.timezone.now(); profile.save()
            goal, _ = Goal.objects.get_or_create(user=user, title="Finish my semester project in 6 weeks", defaults={"why":"Build something I am proud of", "category":"study", "horizon":"month", "target_date":date.today()+timedelta(days=42), "color":"teal", "priority":4})
            if not goal.tasks.exists():
                for order, title in enumerate(["Define the project scope", "Gather research", "Build the first draft", "Review and present"]): Task.objects.create(goal=goal, title=title, est_minutes=profile.focus_minutes, priority=4, order=order)
        self.stdout.write(self.style.SUCCESS("Demo personas ready."))

