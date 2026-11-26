from datetime import timedelta
from django.contrib.auth import login, logout, authenticate
from django.db import transaction
from django.utils import timezone
from django.middleware.csrf import get_token
from rest_framework import viewsets
from rest_framework.decorators import api_view, permission_classes, action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from .engine import EngineProfile, schedule
from .models import User, MindProfile, Goal, Task, ScheduleBlock, PlanProposal, CheckIn, CoachMessage
from .serializers import RegisterSerializer, LoginSerializer, ProfileSerializer, GoalSerializer, TaskSerializer, BlockSerializer, ProposalSerializer

@api_view(["GET"])
@permission_classes([AllowAny])
def health(request): return Response({"status": "ok", "database": "ok"})

@api_view(["GET"])
@permission_classes([AllowAny])
def csrf(request): return Response({"csrfToken": get_token(request)})

QUESTIONS = [
    {"id": "energy", "text": "When is your mind sharpest?", "options": [{"label": "Early morning", "value": "lark"}, {"label": "Late morning", "value": "middle"}, {"label": "At night", "value": "owl"}]},
    {"id": "focus", "text": "Your attention usually drifts after…", "options": [{"label": "15 minutes", "value": 15}, {"label": "25 minutes", "value": 25}, {"label": "45 minutes", "value": 45}, {"label": "An hour", "value": 60}]},
    {"id": "starting", "text": "When a task feels important, you…", "options": [{"label": "Start right away", "value": 15}, {"label": "Work steadily", "value": 45}, {"label": "Struggle to begin", "value": 85}]},
    {"id": "structure", "text": "Your ideal day is…", "options": [{"label": "Planned by the hour", "value": 85}, {"label": "A short list", "value": 55}, {"label": "Open and flexible", "value": 20}]},
    {"id": "coach", "text": "When you miss a day, what helps?", "options": [{"label": "A kind reset", "value": "gentle"}, {"label": "Facts and a fix", "value": "balanced"}, {"label": "A firm push", "value": "strict"}]},
]

@api_view(["GET"])
def onboarding_questions(request): return Response({"questions": QUESTIONS})

def profile_from_answers(answers):
    profile = {"chronotype": answers.get("energy", "middle"), "focus_minutes": int(answers.get("focus", 25)), "start_friction": int(answers.get("starting", 50)), "structure": int(answers.get("structure", 50)), "coaching_style": answers.get("coach", "balanced")}
    profile["type_code"] = ("E" if profile["structure"] >= 50 else "I") + ("N" if profile["start_friction"] >= 50 else "S") + ("F" if profile["coaching_style"] == "gentle" else "T") + ("J" if profile["structure"] >= 50 else "P")
    return profile

@api_view(["POST"])
def onboarding_preview(request): return Response(profile_from_answers(request.data.get("answers", {})))

@api_view(["POST"])
def onboarding_complete(request):
    profile = request.user.mind_profile; values = profile_from_answers(request.data.get("answers", {})); basics = request.data.get("basics", {})
    for key, value in values.items(): setattr(profile, key, value)
    for key in ["city", "timezone"]:
        if basics.get(key): setattr(profile, key, str(basics[key])[:64])
    profile.completed_at = timezone.now(); profile.save()
    return Response(ProfileSerializer(profile).data)

@api_view(["GET"])
def account_export(request):
    goals = Goal.objects.filter(user=request.user).prefetch_related("tasks")
    blocks = ScheduleBlock.objects.filter(user=request.user).select_related("task")
    return Response({"user": {"email": request.user.email, "first_name": request.user.first_name}, "profile": ProfileSerializer(request.user.mind_profile).data, "goals": GoalSerializer(goals, many=True).data, "blocks": BlockSerializer(blocks, many=True).data, "exported_at": timezone.now()})

@api_view(["POST"])
@permission_classes([AllowAny])
def register(request):
    s = RegisterSerializer(data=request.data); s.is_valid(raise_exception=True); user = s.save(); login(request, user); MindProfile.objects.create(user=user)
    return Response({"user": {"id": str(user.id), "email": user.email, "first_name": user.first_name}, "onboarding_complete": False}, status=201)

@api_view(["POST"])
@permission_classes([AllowAny])
def login_view(request):
    s = LoginSerializer(data=request.data)
    if not s.is_valid(): return Response({"error": {"code": "invalid_credentials", "message": "Invalid email or password"}}, status=401)
    user = s.validated_data["user"]; login(request, user)
    return Response({"user": {"id": str(user.id), "email": user.email, "first_name": user.first_name}, "onboarding_complete": bool(getattr(user.mind_profile, "completed_at", None))})

@api_view(["POST"])
def logout_view(request): logout(request); return Response(status=204)

@api_view(["GET"])
def me(request): return Response({"id": str(request.user.id), "email": request.user.email, "first_name": request.user.first_name, "onboarding_complete": bool(getattr(request.user.mind_profile, "completed_at", None))})

@api_view(["GET", "PATCH"])
def profile(request):
    p = request.user.mind_profile
    if request.method == "PATCH":
        s = ProfileSerializer(p, data=request.data, partial=True); s.is_valid(raise_exception=True); s.save()
    return Response(ProfileSerializer(p).data)

class GoalViewSet(viewsets.ModelViewSet):
    serializer_class = GoalSerializer
    def get_queryset(self): return Goal.objects.filter(user=self.request.user).prefetch_related("tasks")
    def perform_create(self, serializer): serializer.save(user=self.request.user)
    @action(detail=True, methods=["post"])
    def draft_plan(self, request, pk=None):
        goal = self.get_object(); titles = [f"Define the outcome for {goal.title}", "Create the first small step", f"Make steady progress on {goal.title}", f"Review and finish {goal.title}"]
        tasks = [{"title": x, "est_minutes": 25, "cognitive_load": 2, "priority": 2} for x in titles]
        p = PlanProposal.objects.create(user=request.user, kind="goal_plan", summary=f"Draft a four-step plan for {goal.title}", payload={"goal_id": str(goal.id), "tasks": tasks}, preview={"added": tasks}, expires_at=timezone.now()+timedelta(minutes=30))
        return Response(ProposalSerializer(p).data, status=201)

class TaskViewSet(viewsets.ModelViewSet):
    serializer_class = TaskSerializer
    def get_queryset(self): return Task.objects.filter(goal__user=self.request.user)
    def perform_create(self, serializer): serializer.save(goal=Goal.objects.get(pk=self.request.data["goal"], user=self.request.user))

class BlockViewSet(viewsets.ModelViewSet):
    serializer_class = BlockSerializer; http_method_names = ["get", "patch", "head", "options"]
    def get_queryset(self): return ScheduleBlock.objects.filter(user=self.request.user).select_related("task", "task__goal")

@api_view(["POST"])
def propose_schedule(request):
    p = request.user.mind_profile; goals = Goal.objects.filter(user=request.user, status="active")
    if request.data.get("goal_id"): goals = goals.filter(id=request.data["goal_id"])
    ep = EngineProfile(p.focus_minutes, p.start_friction, p.structure, p.stress_sensitivity, p.chronotype, p.daily_focus_cap)
    blocks, unplaced = schedule(now=timezone.now(), tasks=list(Task.objects.filter(goal__in=goals, status__in=["todo", "in_progress"])), profile=ep)
    payload = {"blocks": [{"task_id": str(x["task"].id), "start_at": x["start_at"].isoformat(), "end_at": x["end_at"].isoformat(), "technique": x["technique"], "reasons": x["reasons"]} for x in blocks], "unplaced": [{"task_id": str(x["task"].id), "minutes": x["minutes"], "reason": x["reason"]} for x in unplaced]}
    proposal = PlanProposal.objects.create(user=request.user, kind="schedule", summary=f"Place {len(blocks)} sessions around your energy", payload=payload, preview={"added": payload["blocks"]}, expires_at=timezone.now()+timedelta(minutes=30))
    return Response(ProposalSerializer(proposal).data, status=201)

@api_view(["POST"])
def proposal_accept(request, pk):
    proposal = PlanProposal.objects.get(pk=pk, user=request.user)
    if proposal.status != "pending": return Response({"error": {"code": "already_resolved", "message": "This proposal is already resolved."}}, status=409)
    with transaction.atomic():
        if proposal.kind == "goal_plan":
            goal = Goal.objects.get(pk=proposal.payload["goal_id"], user=request.user)
            for i, item in enumerate(proposal.payload["tasks"]): Task.objects.create(goal=goal, title=item["title"], est_minutes=item["est_minutes"], cognitive_load=item["cognitive_load"], priority=item["priority"], order=i)
        elif proposal.kind == "reschedule":
            old = ScheduleBlock.objects.get(pk=proposal.payload["block_id"], user=request.user)
            old.status = "superseded"; old.save(update_fields=["status", "updated_at"])
            task = Task.objects.get(pk=proposal.payload["task_id"], goal__user=request.user)
            ScheduleBlock.objects.create(user=request.user, task=task, start_at=proposal.payload["start_at"], end_at=proposal.payload["end_at"], kind="opener", technique="microstart", reasons=[{"code": "MICRO_START", "text": "Starting is the hard part, so this opens with five easy minutes."}])
        else:
            for item in proposal.payload["blocks"]:
                task = Task.objects.get(pk=item["task_id"], goal__user=request.user)
                ScheduleBlock.objects.create(user=request.user, task=task, start_at=item["start_at"], end_at=item["end_at"], technique=item["technique"], reasons=item["reasons"])
        proposal.status = "applied"; proposal.save(update_fields=["status"])
    return Response(ProposalSerializer(proposal).data)

@api_view(["POST"])
def proposal_reject(request, pk):
    proposal = PlanProposal.objects.get(pk=pk, user=request.user); proposal.status = "rejected"; proposal.save(update_fields=["status"]); return Response(ProposalSerializer(proposal).data)

@api_view(["GET"])
def dashboard(request):
    goals = Goal.objects.filter(user=request.user, status="active"); blocks = ScheduleBlock.objects.filter(user=request.user, start_at__date=timezone.localdate()).select_related("task", "task__goal")
    return Response({"greeting": f"Good day, {request.user.first_name}.", "coach_line": "One small start is enough today.", "goals": GoalSerializer(goals, many=True).data, "today": BlockSerializer(blocks, many=True).data, "llm_mode": "offline"})

@api_view(["POST"])
def lens_compare(request):
    goal = Goal.objects.get(pk=request.data.get("goal_id"), user=request.user)
    tasks = list(goal.tasks.filter(status__in=["todo", "in_progress"]))
    me = request.user.mind_profile
    left = EngineProfile(me.focus_minutes, me.start_friction, me.structure, me.stress_sensitivity, me.chronotype, me.daily_focus_cap)
    right = EngineProfile(60, 15, 85, 20, "lark", 240)
    def preview(profile):
        blocks, _ = schedule(now=timezone.now(), tasks=tasks, profile=profile, horizon_days=7)
        return [{"start_at": b["start_at"].isoformat(), "end_at": b["end_at"].isoformat(), "task": b["task"].title, "technique": b["technique"]} for b in blocks]
    return Response({"left": {"label": "You", "params": {"focus_minutes": left.focus_minutes, "technique": __import__("core.engine", fromlist=["technique"]).technique(left)[0], "chronotype": left.chronotype}, "blocks": preview(left)}, "right": {"label": "Hamza · demo mind", "params": {"focus_minutes": right.focus_minutes, "technique": __import__("core.engine", fromlist=["technique"]).technique(right)[0], "chronotype": right.chronotype}, "blocks": preview(right)}, "differences": [{"key": "focus_minutes", "left": left.focus_minutes, "right": right.focus_minutes}, {"key": "technique", "left": __import__("core.engine", fromlist=["technique"]).technique(left)[0], "right": "deep_block"}]})

@api_view(["GET", "POST"])
def coach_messages(request):
    if request.method == "GET":
        messages = CoachMessage.objects.filter(user=request.user).order_by("created_at")[:30]
        return Response({"messages": [{"role": m.role, "text": m.text, "created_at": m.created_at} for m in messages], "llm_mode": "offline"})
    text = str(request.data.get("message", "")).strip()
    if not text or len(text) > 2000: return Response({"error": {"code": "validation_error", "message": "Message must be between 1 and 2,000 characters."}}, status=400)
    CoachMessage.objects.create(user=request.user, role="user", text=text)
    lowered = text.lower(); blocker = "overwhelmed" if any(x in lowered for x in ["too big", "overwhelmed", "can't start", "couldn't start", "stuck"]) else "unclear" if "don't know" in lowered or "unclear" in lowered else None
    style = request.user.mind_profile.coaching_style
    reply = "Let’s make the next step smaller. One five-minute start is enough." if style == "gentle" else "The next step is smaller than the whole goal. Start with five minutes, then reassess." if style == "strict" else "That sounds like a start-friction problem, not a motivation failure. I can make the next block a five-minute opener."
    proposal = None
    if blocker:
        block = ScheduleBlock.objects.filter(user=request.user, status="planned", start_at__gte=timezone.now()).order_by("start_at").first()
        if block:
            proposal = PlanProposal.objects.create(user=request.user, kind="reschedule", summary=f"Turn the next session into a five-minute opener for {block.task.title}", payload={"block_id": block.id, "start_at": block.start_at.isoformat(), "end_at": (block.start_at + timedelta(minutes=5)).isoformat(), "task_id": block.task_id}, preview={"changed": [block.id]}, expires_at=timezone.now()+timedelta(minutes=30))
    coach = CoachMessage.objects.create(user=request.user, role="coach", text=reply)
    return Response({"reply": {"id": coach.id, "text": reply}, "blocker": blocker, "proposal": ProposalSerializer(proposal).data if proposal else None, "run": {"provider": "offline", "status": "fallback", "steps": [{"tool": "get_profile", "summary": "Read your planning style"}, {"tool": "get_schedule", "summary": "Read the next scheduled block"}, {"tool": "propose_microstart", "summary": "Prepare a reversible five-minute opener"}]}})

@api_view(["POST"])
def check_in(request, pk):
    block = ScheduleBlock.objects.get(pk=pk, user=request.user)
    outcome = request.data.get("outcome")
    if outcome not in {"done", "partial", "skipped"}: return Response({"error": {"code": "validation_error", "message": "Outcome must be done, partial or skipped."}}, status=400)
    CheckIn.objects.update_or_create(block=block, defaults={"user": request.user, "outcome": outcome, "blocker": request.data.get("blocker", ""), "note": request.data.get("note", "")})
    block.status = "done" if outcome == "done" else "partial" if outcome == "partial" else "missed"; block.save(update_fields=["status", "updated_at"])
    recent = list(CheckIn.objects.filter(user=request.user).order_by("-created_at")[:3]); learned = None
    if len(recent) == 3 and all(item.outcome != "done" for item in recent):
        profile_obj = request.user.mind_profile; old = profile_obj.focus_minutes; profile_obj.focus_minutes = max(15, old - 10); profile_obj.save(update_fields=["focus_minutes"])
        learned = f"I noticed shorter sessions may fit better right now, so I adjusted your focus rhythm from {old} to {profile_obj.focus_minutes} minutes."
    return Response({"block": BlockSerializer(block).data, "learned": learned})

