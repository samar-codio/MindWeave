from datetime import datetime, timezone
from django.test import TestCase
from django.urls import reverse
from .engine import EngineProfile, schedule, technique
from .models import User, MindProfile, Goal, Task

class EngineTests(TestCase):
    def test_technique_rules(self):
        self.assertEqual(technique(EngineProfile(start_friction=80))[0], "microstart")
        self.assertEqual(technique(EngineProfile(focus_minutes=60))[0], "deep_block")
    def test_schedule_is_explainable(self):
        user = User.objects.create_user("a@example.com", "long-password")
        goal = Goal.objects.create(user=user, title="Ship", target_date="2099-01-01")
        task = Task.objects.create(goal=goal, title="First step", est_minutes=25)
        blocks, unplaced = schedule(now=datetime(2026, 1, 1, 8, tzinfo=timezone.utc), tasks=[task], profile=EngineProfile())
        self.assertFalse(unplaced); self.assertTrue(blocks[0]["reasons"])

class ApiTests(TestCase):
    def test_health_and_register(self):
        self.assertEqual(self.client.get("/api/v1/health/").json()["status"], "ok")
        response = self.client.post("/api/v1/auth/register/", {"email":"test@example.com", "first_name":"Test", "password":"long-password"}, content_type="application/json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(self.client.get("/api/v1/auth/me/").status_code, 200)

