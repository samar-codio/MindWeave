import os
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from core.engine import EngineProfile, schedule
from core.models import CheckIn, Goal, MindProfile, ProfileInsight, ScheduleBlock, Task
from core.views import adapt_profile


class Command(BaseCommand):
    help = "Reset only the local Ayesha and Hamza demo accounts with plans and real learning history."

    def handle(self, *args, **kwargs):
        if not settings.DEBUG:
            raise CommandError("seed_demo is available only when DEBUG=True.")
        password = os.environ.get("DEMO_PASSWORD", "demo-password-123")
        if len(password) < 10:
            raise CommandError("DEMO_PASSWORD must contain at least 10 characters.")
        User = get_user_model()
        personas = [
            ("ayesha@demo.local", "Ayesha", {"type_code": "INFP", "chronotype": "owl", "focus_minutes": 25, "start_friction": 85, "structure": 45, "social_energy": 35, "info_style": 70, "stress_sensitivity": 70, "coaching_style": "gentle", "environment": "noisy", "daily_focus_cap": 120}),
            ("hamza@demo.local", "Hamza", {"type_code": "ESTJ", "chronotype": "lark", "focus_minutes": 60, "start_friction": 15, "structure": 85, "social_energy": 70, "info_style": 45, "stress_sensitivity": 30, "coaching_style": "strict", "environment": "quiet", "daily_focus_cap": 240}),
        ]
        now = timezone.now()
        for email, name, values in personas:
            with transaction.atomic():
                user, _ = User.objects.get_or_create(email=email, defaults={"first_name": name})
                user.first_name = name
                user.set_password(password)
                user.save()
                user.proposals.all().delete()
                user.coach_messages.all().delete()
                ProfileInsight.objects.filter(user=user).delete()
                Goal.objects.filter(user=user).delete()

                profile, _ = MindProfile.objects.get_or_create(user=user)
                for key, value in values.items():
                    setattr(profile, key, value)
                profile.buffer_bonus = 0
                profile.max_task_minutes = 90
                profile.completed_at = now
                profile.save()

                goal = Goal.objects.create(user=user, title="Finish my semester project in 6 weeks", why="Build something I am proud of", category="study", horizon="month", target_date=timezone.localdate()+timedelta(days=42), color="teal", priority=4)
                tasks = [Task.objects.create(goal=goal, title=title, est_minutes=profile.focus_minutes, priority=4, order=index) for index, title in enumerate(["Define the project scope", "Gather research", "Build the first draft", "Review and present"])]

                # Recent history is stored as ordinary sessions and check-ins so the
                # learning screen demonstrates the same evidence path as real use.
                for day in range(17, 3, -1):
                    end = (now-timedelta(days=day)).replace(hour=18, minute=0, second=0, microsecond=0)
                    task = tasks[(14-day) % len(tasks)]
                    block = ScheduleBlock.objects.create(user=user, task=task, start_at=end-timedelta(minutes=profile.focus_minutes), end_at=end, kind="focus", technique="microstart" if profile.start_friction >= 65 else "deep_block", status="missed")
                    if name == "Ayesha":
                        outcome = "skipped" if day <= 9 else ("done" if day % 2 else "partial")
                        energy = 2
                        blocker = "overwhelmed" if day <= 3 else ""
                    else:
                        outcome = "done" if day <= 8 else ("done" if day % 2 else "partial")
                        energy = 5 if day <= 8 else 4
                        blocker = ""
                    block.status = "missed" if outcome == "skipped" else "partial" if outcome == "partial" else "done"
                    block.save(update_fields=["status", "updated_at"])
                    checkin = CheckIn.objects.create(user=user, block=block, outcome=outcome, blocker=blocker, energy=energy)
                    CheckIn.objects.filter(pk=checkin.pk).update(created_at=end)

                # Run the actual deterministic adaptation rules on that history.
                insight = adapt_profile(user)
                if insight:
                    # Place the seeded adaptation between the 14 baseline samples
                    # and the later follow-ups so the impact view has a real timeline.
                    ProfileInsight.objects.filter(pk=insight["id"]).update(created_at=now-timedelta(days=3))
                profile.refresh_from_db()
                for day, outcome in [(3, "done"), (2, "partial" if name == "Ayesha" else "done"), (1, "done")]:
                    end = (now-timedelta(days=day)).replace(hour=18, minute=0, second=0, microsecond=0)
                    task = tasks[(3-day) % len(tasks)]
                    block = ScheduleBlock.objects.create(user=user, task=task, start_at=end-timedelta(minutes=profile.focus_minutes), end_at=end, kind="focus", technique="microstart" if profile.start_friction >= 65 else "deep_block", status="partial" if outcome == "partial" else "done")
                    checkin = CheckIn.objects.create(user=user, block=block, outcome=outcome, energy=4 if name == "Ayesha" else 5)
                    CheckIn.objects.filter(pk=checkin.pk).update(created_at=end)
                engine_profile = EngineProfile(profile.focus_minutes, profile.start_friction, profile.structure, profile.stress_sensitivity, profile.chronotype, profile.daily_focus_cap, float(profile.buffer_bonus))
                blocks, _ = schedule(now=now, tasks=tasks, profile=engine_profile, horizon_days=7)
                for item in blocks:
                    ScheduleBlock.objects.create(user=user, task=item["task"], start_at=item["start_at"], end_at=item["end_at"], technique=item["technique"], reasons=item["reasons"])

        self.stdout.write(self.style.SUCCESS("Demo personas reset with current schedules, a 14-session baseline, post-adaptation follow-ups, and genuine learned adaptations."))
