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
    help = "Reset only the local Ahmad and Hassan demo accounts with distinct plans and real learning history."

    def handle(self, *args, **kwargs):
        if not settings.DEBUG:
            raise CommandError("seed_demo is available only when DEBUG=True.")
        password = os.environ.get("DEMO_PASSWORD", "demo-password-123")
        if len(password) < 10:
            raise CommandError("DEMO_PASSWORD must contain at least 10 characters.")
        User = get_user_model()
        personas = [
            {
                "email": "ahmad@demo.local",
                "name": "Ahmad",
                "profile": {"type_code": "ISTJ", "chronotype": "owl", "focus_minutes": 60, "start_friction": 15, "structure": 85, "social_energy": 20, "info_style": 20, "decision_style": 20, "stress_sensitivity": 20, "coaching_style": "balanced", "environment": "quiet", "motivation": "progress", "daily_focus_cap": 240},
                "answers": {"energy": "owl", "focus": 60, "starting": 15, "structure": 85, "coach": "balanced", "recharge": 20, "collaboration": 20, "examples": 20, "details": 20, "decisions": 20, "feedback": 20, "change": 20, "pressure": "act", "setback": "reflect", "motivation": "progress", "environment": "quiet", "strength": "detail-minded", "growth": "focus", "breaks": "quiet-reset", "pride": "craft", "additional_scenarios": {"answers": {"first_step": "A two-minute first action", "interruption": "A note showing my exact next step", "environment": "Reduce noise or visual clutter", "support_style": "Space first, then a check-in"}, "notes": {"first_step": "I prefer independent work, a quiet space, and one uninterrupted deep-focus block. Unstructured social situations can feel uncomfortable; specific, thoughtful feedback is most useful after I have a solid draft."}}},
                "goal_details": "I want a polished, high-quality presentation. I work best independently in a quiet space, with a clear written outline and long, uninterrupted focus. Unstructured social interaction can feel uncomfortable, so I prefer to develop a strong solo draft first and then ask for specific feedback. I want to deliver confidently and do excellent work.",
                "tasks": [
                    ("Prepare the final project presentation", 60, "Ahmad's shared goal task: work alone in a quiet room; use one uninterrupted deep-focus block to shape the core argument before polishing.", False),
                    ("Write a private one-page storyline", 45, "Draft the opening, three key points, and conclusion independently before opening slide software.", False),
                    ("Build slides from the solo outline", 60, "Turn the approved outline into a clean, evidence-led slide deck without switching into group brainstorming.", False),
                    ("Rehearse alone, then request focused feedback", 30, "Practice privately once, then ask one trusted person for feedback on two specific questions.", True),
                ],
            },
            {
                "email": "hassan@demo.local",
                "name": "Hassan",
                "profile": {"type_code": "ENFJ", "chronotype": "lark", "focus_minutes": 25, "start_friction": 15, "structure": 35, "social_energy": 85, "info_style": 80, "decision_style": 80, "stress_sensitivity": 35, "coaching_style": "gentle", "environment": "moderate", "motivation": "social", "daily_focus_cap": 210},
                "answers": {"energy": "lark", "focus": 25, "starting": 15, "structure": 35, "coach": "gentle", "recharge": 80, "collaboration": 80, "examples": 80, "details": 80, "decisions": 80, "feedback": 80, "change": 35, "pressure": "connect", "setback": "support", "motivation": "social", "environment": "moderate", "strength": "supportive", "growth": "asking", "breaks": "social-reset", "pride": "teamwork", "additional_scenarios": {"answers": {"first_step": "Someone starting alongside me", "interruption": "Finish the interruption fully, then switch back", "environment": "Work near another focused person", "support_style": "Thinking it through together"}, "notes": {"first_step": "I get energy from people, talking ideas through, and quick feedback. Shared milestones and rehearsing with an audience help me stay engaged; long solo stretches drain momentum."}}},
                "goal_details": "I want a lively, high-quality presentation. I gain energy from people and do my best by brainstorming out loud, sharing responsibilities, getting quick feedback, and rehearsing with an audience. Long solo stretches drain my momentum, so I want a collaborative approach with short individual follow-through between check-ins. I want the group to deliver confidently and do excellent work.",
                "tasks": [
                    ("Prepare the final project presentation", 25, "Hassan's shared goal task: start with an energetic group brainstorm, divide clear roles, and use short focused follow-through between quick team check-ins.", True),
                    ("Brainstorm the opening and examples together", 25, "Invite classmates to build on each other's ideas and agree on the presentation's central story.", True),
                    ("Split slide sections and combine the draft", 30, "Give each person a clear section, then bring the pieces together in a short collaborative review.", True),
                    ("Rehearse with classmates and use feedback", 25, "Practice for a small audience, ask what was memorable or unclear, and make one focused revision.", True),
                ],
            },
        ]
        now = timezone.now()
        for persona in personas:
            email = persona["email"]
            name = persona["name"]
            values = persona["profile"]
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
                profile.reflection_answers = persona["answers"]
                profile.buffer_bonus = 0
                profile.max_task_minutes = 90
                profile.completed_at = now
                profile.save()

                goal = Goal.objects.create(user=user, title="Prepare the final project presentation", why=persona["goal_details"], category="study", horizon="month", target_date=timezone.localdate()+timedelta(days=42), color="teal", priority=4)
                tasks = [Task.objects.create(goal=goal, title=title, notes=notes, est_minutes=minutes, is_social=is_social, priority=4, order=index) for index, (title, minutes, notes, is_social) in enumerate(persona["tasks"])]

                # Recent history is stored as ordinary sessions and check-ins so the
                # learning screen demonstrates the same evidence path as real use.
                for day in range(17, 3, -1):
                    end = (now-timedelta(days=day)).replace(hour=18, minute=0, second=0, microsecond=0)
                    task = tasks[(14-day) % len(tasks)]
                    block = ScheduleBlock.objects.create(user=user, task=task, start_at=end-timedelta(minutes=profile.focus_minutes), end_at=end, kind="focus", technique="microstart" if profile.start_friction >= 65 else "deep_block", status="missed")
                    if name == "Ahmad":
                        outcome = "done" if day <= 11 or day % 2 else "partial"
                        energy = 5
                    else:
                        outcome = "done" if day <= 11 or day % 3 else "partial"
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
                follow_ups = [(3, "done"), (2, "done" if name == "Ahmad" else "partial"), (1, "done")]
                for day, outcome in follow_ups:
                    end = (now-timedelta(days=day)).replace(hour=18, minute=0, second=0, microsecond=0)
                    task = tasks[(3-day) % len(tasks)]
                    block = ScheduleBlock.objects.create(user=user, task=task, start_at=end-timedelta(minutes=profile.focus_minutes), end_at=end, kind="focus", technique="microstart" if profile.start_friction >= 65 else "deep_block", status="partial" if outcome == "partial" else "done")
                    checkin = CheckIn.objects.create(user=user, block=block, outcome=outcome, energy=5 if name == "Ahmad" else 4)
                    CheckIn.objects.filter(pk=checkin.pk).update(created_at=end)
                engine_profile = EngineProfile(profile.focus_minutes, profile.start_friction, profile.structure, profile.stress_sensitivity, profile.chronotype, profile.daily_focus_cap, float(profile.buffer_bonus))
                blocks, _ = schedule(now=now, tasks=tasks, profile=engine_profile, horizon_days=7)
                for item in blocks:
                    ScheduleBlock.objects.create(user=user, task=item["task"], start_at=item["start_at"], end_at=item["end_at"], technique=item["technique"], reasons=item["reasons"])

        self.stdout.write(self.style.SUCCESS("Ahmad and Hassan demo personas reset with contrasting plans, a 14-session baseline, post-adaptation follow-ups, and genuine learned adaptations."))
