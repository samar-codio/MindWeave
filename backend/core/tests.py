from datetime import datetime, timezone, timedelta
from django.test import TestCase, Client
from django.test import override_settings
from django.core.management import call_command, CommandError
from unittest.mock import patch
from django.urls import reverse
from django.utils import timezone as django_timezone
from .engine import EngineProfile, schedule, technique
from .models import User, MindProfile, Goal, Task, ScheduleBlock, ProfileInsight, CheckIn
from .views import mind_context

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

    def test_signup_login_and_complete_reflection(self):
        response=self.client.post("/api/v1/auth/register/", {"email":"new@example.com","first_name":"New User","password":"long-password"}, content_type="application/json")
        self.assertEqual(response.status_code,201)
        questions=self.client.get("/api/v1/onboarding/questions/").json()["questions"]
        answers={q["id"]:q["options"][0]["value"] for q in questions}
        completed=self.client.post("/api/v1/onboarding/complete/", {"answers":answers,"basics":{"timezone":"Asia/Karachi"}}, content_type="application/json")
        self.assertEqual(completed.status_code,200,completed.content)
        self.assertEqual(completed.json()["reflection_answers"],answers)
        self.assertEqual(self.client.get("/api/v1/profile/mind-map/").status_code,200)
        self.client.post("/api/v1/auth/logout/")
        login=self.client.post("/api/v1/auth/login/", {"email":"new@example.com","password":"long-password"}, content_type="application/json")
        self.assertEqual(login.status_code,200)
        self.assertTrue(login.json()["onboarding_complete"])

    def test_login_bearer_token_authenticates_without_session_cookie(self):
        user = User.objects.create_user("bearer@example.com", "long-password")
        MindProfile.objects.create(user=user)
        response = self.client.post(
            "/api/v1/auth/login/",
            {"email": "bearer@example.com", "password": "long-password"},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        bearer = response.json().get("bearer_token")
        self.assertTrue(bearer)
        self.client.logout()
        profile = self.client.get(
            "/api/v1/profile/", HTTP_AUTHORIZATION=f"Bearer {bearer}"
        )
        self.assertEqual(profile.status_code, 200, profile.content)
        self.assertEqual(profile.json()["focus_minutes"], user.mind_profile.focus_minutes)

    def test_incomplete_reflection_has_actionable_validation_error(self):
        self.client.post("/api/v1/auth/register/", {"email":"incomplete@example.com","first_name":"New User","password":"long-password"}, content_type="application/json")
        response=self.client.post("/api/v1/onboarding/complete/", {"answers":{}}, content_type="application/json")
        self.assertEqual(response.status_code,400)
        self.assertIn("answer all",response.json()["error"]["message"].lower())

    def test_login_and_registration_rejections_are_actionable(self):
        user=User.objects.create_user("valid@example.com","correct-password")
        MindProfile.objects.create(user=user)
        bad_login=self.client.post("/api/v1/auth/login/", {"email":"valid@example.com","password":"wrong-password"}, content_type="application/json")
        self.assertEqual(bad_login.status_code,401)
        self.assertEqual(bad_login.json()["error"]["message"],"Invalid email or password")
        duplicate=self.client.post("/api/v1/auth/register/", {"email":"valid@example.com","first_name":"Test","password":"another-password"}, content_type="application/json")
        self.assertEqual(duplicate.status_code,400)
        self.assertIn("email",duplicate.json())
        weak=self.client.post("/api/v1/auth/register/", {"email":"weak@example.com","first_name":"Test","password":"short"}, content_type="application/json")
        self.assertEqual(weak.status_code,400)
        self.assertIn("password",weak.json())

    def test_browser_csrf_flow_register_then_submit_onboarding(self):
        client=Client(enforce_csrf_checks=True)
        origin="http://localhost:5174"
        csrf=client.get("/api/v1/auth/csrf/",HTTP_HOST="localhost:5174")
        self.assertEqual(csrf.status_code,200)
        # Vite may proxy with the backend Host while preserving the browser's frontend Origin.
        headers={"HTTP_HOST":"127.0.0.1:8007","HTTP_ORIGIN":origin,"HTTP_X_CSRFTOKEN":csrf.json()["csrfToken"]}
        registered=client.post("/api/v1/auth/register/", {"email":"csrf@example.com","first_name":"Csrf","password":"long-password"}, content_type="application/json",**headers)
        self.assertEqual(registered.status_code,201,registered.content)
        # login() rotates the CSRF secret; the frontend fetches a fresh token before each write.
        csrf=client.get("/api/v1/auth/csrf/",HTTP_HOST="localhost:5174")
        headers["HTTP_X_CSRFTOKEN"]=csrf.json()["csrfToken"]
        questions=client.get("/api/v1/onboarding/questions/",HTTP_HOST="localhost:5174").json()["questions"]
        answers={q["id"]:q["options"][0]["value"] for q in questions}
        saved=client.post("/api/v1/onboarding/complete/", {"answers":answers}, content_type="application/json",**headers)
        self.assertEqual(saved.status_code,200,saved.content)

    def test_repeated_checkins_create_evidence_and_can_be_undone(self):
        user=User.objects.create_user("learn@example.com","long-password")
        profile=MindProfile.objects.create(user=user,focus_minutes=25)
        goal=Goal.objects.create(user=user,title="Study")
        task=Task.objects.create(goal=goal,title="Read",est_minutes=30)
        self.client.force_login(user)
        now=django_timezone.now()
        last=None
        for index in range(6):
            end=now-timedelta(minutes=10+index)
            block=ScheduleBlock.objects.create(user=user,task=task,start_at=end-timedelta(minutes=30),end_at=end,kind="focus")
            last=self.client.post(f"/api/v1/blocks/{block.pk}/check-in/", {"outcome":"skipped","energy":2}, content_type="application/json")
        self.assertEqual(last.status_code,200,last.content)
        self.assertEqual(last.json()["learned"]["rule_code"],"A1_SHORTER")
        profile.refresh_from_db(); self.assertEqual(profile.focus_minutes,15)
        insight=ProfileInsight.objects.get(user=user,rule_code="A1_SHORTER")
        undo=self.client.post(f"/api/v1/profile/insights/{insight.pk}/undo/")
        self.assertEqual(undo.status_code,200,undo.content)
        profile.refresh_from_db(); self.assertEqual(profile.focus_minutes,25)

    def test_temporary_checkin_is_saved_but_excluded_from_learning(self):
        user=User.objects.create_user("temporary@example.com","long-password")
        MindProfile.objects.create(user=user,focus_minutes=25)
        goal=Goal.objects.create(user=user,title="Study")
        task=Task.objects.create(goal=goal,title="Read",est_minutes=30)
        self.client.force_login(user)
        end=django_timezone.now()-timedelta(minutes=10)
        block=ScheduleBlock.objects.create(user=user,task=task,start_at=end-timedelta(minutes=30),end_at=end,kind="focus")
        response=self.client.post(f"/api/v1/blocks/{block.pk}/check-in/", {"outcome":"skipped","energy":1,"temporary_pattern":True}, content_type="application/json")
        self.assertEqual(response.status_code,200,response.content)
        from .models import CheckIn
        checkin=CheckIn.objects.get(block=block)
        self.assertTrue(checkin.temporary_pattern)
        self.assertIsNone(response.json()["learned"])
        impact=self.client.get("/api/v1/impact/")
        self.assertEqual(impact.status_code,200)
        self.assertEqual(impact.json()["checkins"],0)

    def test_stale_schedule_proposal_is_not_applied(self):
        user=User.objects.create_user("stale@example.com","long-password")
        MindProfile.objects.create(user=user)
        goal=Goal.objects.create(user=user,title="Study")
        task=Task.objects.create(goal=goal,title="Read",est_minutes=25)
        self.client.force_login(user)
        proposal=self.client.post("/api/v1/schedule/propose/", {"goal_id":goal.pk}, content_type="application/json")
        self.assertEqual(proposal.status_code,201,proposal.content)
        task.title="Changed after the proposal"; task.save()
        response=self.client.post(f"/api/v1/proposals/{proposal.json()['id']}/accept/")
        self.assertEqual(response.status_code,409,response.content)
        self.assertEqual(response.json()["error"]["code"],"stale_proposal")
        self.assertFalse(ScheduleBlock.objects.filter(user=user,status="planned").exists())

class DemoSeedTests(TestCase):
    @override_settings(DEBUG=True)
    def test_seed_demo_is_repeatable_and_builds_real_learning_history(self):
        call_command("seed_demo", verbosity=0)
        call_command("seed_demo", verbosity=0)
        ahmad=User.objects.get(email="ahmad@demo.local")
        hassan=User.objects.get(email="hassan@demo.local")
        ahmad_goal=Goal.objects.get(user=ahmad)
        hassan_goal=Goal.objects.get(user=hassan)
        self.assertEqual(ahmad_goal.title,hassan_goal.title)
        self.assertEqual(CheckIn.objects.filter(user=ahmad).count(),17)
        self.assertEqual(CheckIn.objects.filter(user=hassan).count(),17)
        self.assertEqual(ProfileInsight.objects.filter(user=ahmad).count(),1)
        self.assertEqual(ProfileInsight.objects.filter(user=hassan).count(),1)
        ahmad_task=Task.objects.get(goal=ahmad_goal,title="Prepare the final project presentation")
        hassan_task=Task.objects.get(goal=hassan_goal,title="Prepare the final project presentation")
        self.assertNotEqual(ahmad_task.notes,hassan_task.notes)
        self.assertFalse(ahmad_task.is_social)
        self.assertTrue(hassan_task.is_social)
        self.assertLess(ahmad.mind_profile.social_energy,hassan.mind_profile.social_energy)
        self.assertGreater(ahmad.mind_profile.focus_minutes,hassan.mind_profile.focus_minutes)
        context,_=mind_context(ahmad)
        self.assertIn("uninterrupted deep-focus",context["active_goals_and_tasks"][0]["tasks"][0]["details"])
        self.assertGreater(ScheduleBlock.objects.filter(user=ahmad,status="planned").count(),0)
        self.client.force_login(ahmad)
        impact=self.client.get("/api/v1/impact/")
        self.assertEqual(impact.status_code,200)
        self.assertEqual(impact.json()["adaptations"][0]["after"]["count"],3)
        self.assertEqual(impact.json()["adaptations"][0]["after"]["completion"],100)
        self.assertTrue(ahmad.check_password("demo-password-123"))

    @override_settings(DEBUG=False)
    def test_seed_demo_refuses_non_debug_environment(self):
        with self.assertRaises(CommandError):
            call_command("seed_demo", verbosity=0)

class VertexIntegrationTests(TestCase):
    def setUp(self):
        self.user=User.objects.create_user("vertex@example.com","long-password")
        MindProfile.objects.create(user=self.user,coaching_style="gentle")
        self.goal=Goal.objects.create(user=self.user,title="Prepare a portfolio")
        self.task=Task.objects.create(goal=self.goal,title="Select work samples",est_minutes=25)
        self.client.force_login(self.user)

    @override_settings(LLM_PROVIDER="vertex",GOOGLE_CLOUD_PROJECT="mindweave-test")
    @patch("core.views.generate_json")
    def test_vertex_goal_draft_is_structured_bounded_and_still_a_proposal(self,generate):
        generate.return_value={"tasks":[{"title":f"Step {i}","est_minutes":500,"cognitive_load":5} for i in range(4)]}
        response=self.client.post(f"/api/v1/goals/{self.goal.pk}/draft_plan/",content_type="application/json")
        self.assertEqual(response.status_code,201,response.content)
        self.assertEqual(response.json()["llm_mode"],"vertex")
        self.assertEqual(response.json()["status"],"pending")
        self.assertTrue(all(task["est_minutes"]<=90 and task["cognitive_load"]<=3 for task in response.json()["payload"]["tasks"]))
        self.assertEqual(Task.objects.filter(goal=self.goal).count(),1)

    @override_settings(LLM_PROVIDER="vertex",GOOGLE_CLOUD_PROJECT="mindweave-test")
    @patch("core.views.generate_json")
    def test_vertex_coach_reply_uses_minimal_prompt_and_action_is_server_controlled(self,generate):
        generate.return_value={"reply":"That sounds exhausting. I can offer a gentler restart."}
        future=django_timezone.now()+timedelta(hours=2)
        ScheduleBlock.objects.create(user=self.user,task=self.task,start_at=future,end_at=future+timedelta(minutes=25),status="planned")
        response=self.client.post("/api/v1/coach/messages/",{"message":"I am tired today"},content_type="application/json")
        self.assertEqual(response.status_code,200,response.content)
        self.assertEqual(response.json()["llm_mode"],"vertex")
        self.assertEqual(response.json()["blocker"],"tired")
        self.assertIn("tomorrow",response.json()["proposal"]["summary"])
        self.assertIn("I am tired today",generate.call_args.kwargs["prompt"])
        self.assertNotIn(self.user.email,str(generate.call_args))

    @override_settings(LLM_PROVIDER="vertex",GOOGLE_CLOUD_PROJECT="mindweave-test")
    @patch("core.views.generate_json")
    def test_vertex_coach_keeps_long_valid_answer_and_bounds_it(self,generate):
        generate.return_value={"reply":"A useful tailored answer. " * 60}
        response=self.client.post("/api/v1/coach/messages/",{"message":"Help me plan"},content_type="application/json")
        self.assertEqual(response.status_code,200,response.content)
        self.assertEqual(response.json()["llm_mode"],"vertex")
        self.assertEqual(len(response.json()["reply"]["text"]),900)

    @override_settings(LLM_PROVIDER="vertex",GOOGLE_CLOUD_PROJECT="mindweave-test")
    @patch("core.views.generate_json",side_effect=__import__("core.ai_provider",fromlist=["VertexUnavailable"]).VertexUnavailable())
    def test_vertex_failure_falls_back_to_offline_coach(self,generate):
        response=self.client.post("/api/v1/coach/messages/",{"message":"I feel stuck"},content_type="application/json")
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.json()["llm_mode"],"vertex-fallback")

    @override_settings(LLM_PROVIDER="vertex",GOOGLE_CLOUD_PROJECT="mindweave-test",LLM_DAILY_CALL_LIMIT=10)
    @patch("google.genai.Client")
    def test_vertex_adapter_uses_sdk_structured_output_without_network(self,client_class):
        from types import SimpleNamespace
        from core.ai_provider import generate_json
        client_class.return_value.models.generate_content.return_value=SimpleNamespace(text='{"ok":true}')
        result=generate_json(system="system",prompt="prompt",schema={"type":"object","properties":{"ok":{"type":"boolean"}},"required":["ok"]})
        self.assertEqual(result,{"ok":True})
        self.assertEqual(client_class.call_args.kwargs["project"],"mindweave-test")
        self.assertEqual(client_class.return_value.models.generate_content.call_args.kwargs["model"],"gemini-3.8-flash")

