from datetime import timedelta
from decimal import Decimal
import hashlib
import json
import base64
import binascii
from django.contrib.auth import login, logout, authenticate
from django.db import transaction
from django.utils import timezone
from django.middleware.csrf import get_token
from rest_framework import viewsets
from rest_framework.decorators import api_view, permission_classes, action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from .engine import EngineProfile, schedule
from .ai_provider import active_provider, generate_json, generate_audio_json, VertexUnavailable
from .models import User, MindProfile, Goal, Task, ScheduleBlock, PlanProposal, CheckIn, CoachMessage, ProfileInsight, PlanMessage, Feedback
from .serializers import RegisterSerializer, LoginSerializer, ProfileSerializer, GoalSerializer, TaskSerializer, BlockSerializer, ProposalSerializer

def mind_context(user):
    """Build a small, explainable snapshot of the user's own planning signals."""
    profile = user.mind_profile
    answers = profile.reflection_answers or {}
    onboarding = {}
    for question in QUESTIONS:
        value = answers.get(question["id"])
        option = next((item["label"] for item in question["options"] if type(item["value"]) is type(value) and item["value"] == value), None)
        if option:
            onboarding[question["text"]] = option
    scenarios = answers.get("additional_scenarios", {})
    adaptations = list(ProfileInsight.objects.filter(user=user, undone_at__isnull=True).order_by("-created_at")[:5])
    checkins = list(CheckIn.objects.filter(user=user, temporary_pattern=False).order_by("-created_at")[:8])
    active_goals = list(user.goals.filter(status="active").prefetch_related("tasks").order_by("created_at")[:5])
    context = {
        "planning_preferences": {
            "focus_minutes": profile.focus_minutes,
            "best_focus_time": profile.chronotype,
            "structure_preference_0_to_100": profile.structure,
            "starting_friction_0_to_100": profile.start_friction,
            "stress_sensitivity_self_rating_0_to_100": profile.stress_sensitivity,
            "social_energy_self_rating_0_to_100": profile.social_energy,
            "information_style_0_to_100": profile.info_style,
            "decision_style_0_to_100": profile.decision_style,
            "coaching_style": profile.coaching_style,
            "motivation": profile.motivation,
            "environment": profile.environment,
        },
        "onboarding_reflections": onboarding,
        "additional_scenarios": scenarios,
        "recent_checkins": [{"outcome": item.outcome, "blocker": item.blocker, "energy": item.energy} for item in checkins],
        "learned_adaptations": [{"setting": item.field, "reason": item.reason, "evidence_count": len(item.evidence)} for item in adaptations],
        "active_goals_and_tasks": [{"goal": goal.title, "why": goal.why[:1000], "tasks": [{"title": task.title, "details": task.notes[:500], "focus_minutes": task.est_minutes, "collaborative": task.is_social, "status": task.status} for task in goal.tasks.all()[:8]]} for goal in active_goals],
    }
    summary = f"{profile.focus_minutes}-minute focus rhythm · {profile.chronotype} focus window · structure {profile.structure}/100 · starting friction {profile.start_friction}/100 · {profile.coaching_style} coaching · {len(scenarios.get('answers', {})) if isinstance(scenarios, dict) else 0} extra scenarios answered · {len(adaptations)} learned adjustments"
    return context, summary

@api_view(["GET"])
@permission_classes([AllowAny])
def health(request): return Response({"status": "ok", "database": "ok"})

@api_view(["GET"])
@permission_classes([AllowAny])
def csrf(request): return Response({"csrfToken": get_token(request)})

@api_view(["POST"])
def submit_feedback(request):
    category = str(request.data.get("category", "experience"))
    message = str(request.data.get("message", "")).strip()
    valid_categories = {key for key, _ in Feedback.CATEGORIES}
    if category not in valid_categories or not message or len(message) > 3000:
        return Response({"error": {"code": "validation_error", "message": "Choose a feedback type and enter up to 3,000 characters."}}, status=400)
    feedback = Feedback.objects.create(user=request.user, category=category, message=message)
    return Response({"id": feedback.pk, "message": "Thanks — your feedback was sent."}, status=201)

QUESTIONS = [
    {"id":"energy","group":"Energy","text":"When does your mind usually feel clearest?","options":[{"label":"Early morning","value":"lark"},{"label":"Late morning or afternoon","value":"middle"},{"label":"Evening or night","value":"owl"}]},
    {"id":"focus","group":"Focus","text":"How long can you usually focus before a reset helps?","options":[{"label":"About 15 minutes","value":15},{"label":"About 25 minutes","value":25},{"label":"About 45 minutes","value":45},{"label":"An hour or more","value":60}]},
    {"id":"starting","group":"Focus","text":"When an important task feels large, getting started is…","options":[{"label":"Usually easy","value":15},{"label":"Manageable with a plan","value":45},{"label":"Often the hardest part","value":85}]},
    {"id":"structure","group":"Structure","text":"Which kind of day helps you do your best work?","options":[{"label":"A clear schedule","value":85},{"label":"A short prioritized list","value":55},{"label":"Room to decide as I go","value":20}]},
    {"id":"coach","group":"Support","text":"When a plan slips, what kind of support feels useful?","options":[{"label":"A kind reset","value":"gentle"},{"label":"Clear facts and a fix","value":"balanced"},{"label":"A direct, firm nudge","value":"strict"}]},
    {"id":"recharge","group":"Energy","text":"After a demanding day, what tends to restore you?","options":[{"label":"Quiet time alone","value":20},{"label":"One or two people I trust","value":50},{"label":"Being around a group","value":80}]},
    {"id":"collaboration","group":"People","text":"For focused work, you usually prefer…","options":[{"label":"Working independently","value":20},{"label":"A mix of solo and shared work","value":50},{"label":"Working alongside others","value":80}]},
    {"id":"examples","group":"Learning","text":"When learning something new, what helps first?","options":[{"label":"A concrete example","value":20},{"label":"A little example and the bigger idea","value":50},{"label":"The big picture","value":80}]},
    {"id":"details","group":"Learning","text":"When solving a problem, your attention goes first to…","options":[{"label":"Specific facts and details","value":20},{"label":"Both details and patterns","value":50},{"label":"Connections and possibilities","value":80}]},
    {"id":"decisions","group":"Decisions","text":"When choosing between options, you tend to start with…","options":[{"label":"Evidence, tradeoffs, and logic","value":20},{"label":"A balance of evidence and people","value":50},{"label":"Values and how people are affected","value":80}]},
    {"id":"feedback","group":"Support","text":"What makes feedback easiest to use?","options":[{"label":"Specific next steps","value":20},{"label":"A clear point with context","value":50},{"label":"Encouragement before critique","value":80}]},
    {"id":"change","group":"Pressure","text":"When plans change unexpectedly, you often…","options":[{"label":"Adapt quickly","value":20},{"label":"Need a moment to reset","value":55},{"label":"Feel unsettled and need a new plan","value":85}]},
    {"id":"pressure","group":"Pressure","text":"When pressure rises, what is most like your first response?","options":[{"label":"I narrow in on one next action","value":"act"},{"label":"I pause and sort through what matters","value":"pause"},{"label":"I reach out or talk it through","value":"connect"}]},
    {"id":"setback","group":"Pressure","text":"After a setback, what usually helps you recover?","options":[{"label":"A little time and a fresh start","value":"reset"},{"label":"Understanding what happened","value":"reflect"},{"label":"Encouragement from someone","value":"support"}]},
    {"id":"motivation","group":"Motivation","text":"What most often keeps you moving toward a goal?","options":[{"label":"Seeing progress","value":"progress"},{"label":"A meaningful deadline","value":"deadline"},{"label":"Doing it with people","value":"social"},{"label":"Curiosity about the result","value":"curiosity"}]},
    {"id":"environment","group":"Environment","text":"Where do you usually focus best?","options":[{"label":"Quiet surroundings","value":"quiet"},{"label":"Some background activity","value":"moderate"},{"label":"A lively, busy place","value":"noisy"}]},
    {"id":"strength","group":"Strengths","text":"Which strength do you most recognize in yourself?","options":[{"label":"I notice details others miss","value":"detail-minded"},{"label":"I connect ideas and see possibilities","value":"idea-connector"},{"label":"I keep going when things get difficult","value":"persistent"},{"label":"I help people feel heard and included","value":"supportive"}]},
    {"id":"growth","group":"Growth","text":"What would you most like to make easier?","options":[{"label":"Getting started sooner","value":"starting"},{"label":"Protecting focus","value":"focus"},{"label":"Planning a realistic amount","value":"pacing"},{"label":"Asking for help or feedback","value":"asking"}]},
    {"id":"breaks","group":"Energy","text":"When you take a break, what helps you return refreshed?","options":[{"label":"A few quiet minutes","value":"quiet-reset"},{"label":"Movement or a change of scene","value":"movement"},{"label":"A brief social check-in","value":"social-reset"}]},
    {"id":"pride","group":"Strengths","text":"Which kind of progress feels most satisfying?","options":[{"label":"Finishing something carefully","value":"craft"},{"label":"Making a useful improvement","value":"impact"},{"label":"Learning something new","value":"learning"},{"label":"Helping a group succeed","value":"teamwork"}]},
]

@api_view(["GET"])
def onboarding_questions(request): return Response({"questions": QUESTIONS})

def profile_from_answers(answers):
    def numeric(key, default):
        try: return max(0, min(100, int(answers.get(key, default))))
        except (TypeError, ValueError): return default
    profile = {"chronotype": answers.get("energy", "middle"), "focus_minutes": min(90, max(15, numeric("focus",25))), "start_friction": numeric("starting",50), "structure": numeric("structure",50), "coaching_style": answers.get("coach", "balanced"), "social_energy": round((numeric("recharge",50) + numeric("collaboration",50))/2), "info_style": round((numeric("examples",50) + numeric("details",50))/2), "decision_style": numeric("decisions",50), "stress_sensitivity": numeric("change",50), "motivation": answers.get("motivation","progress"), "environment": answers.get("environment","moderate")}
    profile["type_code"] = ("E" if profile["social_energy"] >= 50 else "I") + ("N" if profile["info_style"] >= 50 else "S") + ("F" if profile["decision_style"] >= 50 else "T") + ("J" if profile["structure"] >= 50 else "P")
    return profile

@api_view(["POST"])
def onboarding_preview(request):
    answers = request.data.get("answers", {})
    if not isinstance(answers, dict): return Response({"error":{"code":"validation_error","message":"Answers must be an object."}}, status=400)
    return Response(profile_from_answers(answers))

@api_view(["POST"])
def onboarding_complete(request):
    profile = request.user.mind_profile
    answers = request.data.get("answers", {})
    basics = request.data.get("basics", {})
    if not isinstance(basics, dict): basics = {}
    required = {question["id"] for question in QUESTIONS}
    if not isinstance(answers, dict) or not required.issubset(answers): return Response({"error":{"code":"validation_error","message":"Please answer all reflection questions."}}, status=400)
    for question in QUESTIONS:
        allowed = [option["value"] for option in question["options"]]
        value = answers[question["id"]]
        if not any(type(value) is type(option) and value == option for option in allowed): return Response({"error":{"code":"validation_error","message":"One of the answers is not valid."}}, status=400)
    values = profile_from_answers(answers)
    for key, value in values.items(): setattr(profile, key, value)
    profile.reflection_answers = {**(profile.reflection_answers or {}), **{question["id"]: answers.get(question["id"]) for question in QUESTIONS}}
    for key in ["city", "timezone"]:
        if basics.get(key): setattr(profile, key, str(basics[key])[:64])
    profile.completed_at = timezone.now(); profile.save()
    return Response(ProfileSerializer(profile).data)

@api_view(["GET"])
def account_export(request):
    goals = Goal.objects.filter(user=request.user).prefetch_related("tasks")
    blocks = ScheduleBlock.objects.filter(user=request.user).select_related("task")
    return Response({"user": {"email": request.user.email, "first_name": request.user.first_name}, "profile": ProfileSerializer(request.user.mind_profile).data, "goals": GoalSerializer(goals, many=True).data, "blocks": BlockSerializer(blocks, many=True).data, "exported_at": timezone.now()})

@api_view(["GET"])
def mind_map(request):
    profile = request.user.mind_profile
    answers = profile.reflection_answers or {}
    text = lambda key, fallback: next((q["options"][i]["label"] for q in QUESTIONS if q["id"] == key for i, option in enumerate(q["options"]) if option["value"] == answers.get(key)), fallback)
    branches = [
        {"id":"energy","title":"Energy & rhythm","summary":f"{profile.chronotype.title()} · {profile.focus_minutes} min focus","details":[f"Peak time: {text('energy','Not set')}",f"Recharge: {text('recharge','Not set')}",f"Break reset: {text('breaks','Not set')}"]},
        {"id":"focus","title":"Focus & structure","summary":f"{'A gentle start helps' if profile.start_friction >= 65 else 'Gets going readily' if profile.start_friction <= 35 else 'A little runway helps'} · {profile.structure}/100 structure","details":[f"Starting: {text('starting','Not set')}",f"Ideal day: {text('structure','Not set')}",f"Growth goal: {text('growth','Not set')}",f"Try this: {'shrink the first step to two minutes' if profile.start_friction >= 65 else 'protect one focus block before adding more'}"]},
        {"id":"people","title":"People & learning","summary":f"{profile.social_energy}/100 social energy · {profile.info_style}/100 big-picture","details":[f"Work style: {text('collaboration','Not set')}",f"Learning: {text('examples','Not set')}",f"Problem lens: {text('details','Not set')}"]},
        {"id":"pressure","title":"Emotional patterns","summary":f"{'A reset can help' if profile.stress_sensitivity >= 65 else 'Often adapts to change' if profile.stress_sensitivity <= 35 else 'Some transition time may help'} · self-described","details":[f"Change response: {text('change','Not set')}",f"First response: {text('pressure','Not set')}",f"Recovery: {text('setback','Not set')}","These are reflection prompts, not emotion scores or a mental health assessment."]},
        {"id":"strengths","title":"Strengths & motivation","summary":f"Strength: {text('strength','Still exploring')}","details":[f"Pride in: {text('pride','Not set')}",f"Motivation: {text('motivation','Not set')}",f"Decision lens: {text('decisions','Not set')}"]},
        {"id":"growth","title":"Growth direction","summary":f"Working on: {text('growth','Not set')}","details":[f"Support: {text('coach','Not set')}",f"Environment: {text('environment','Not set')}",f"Useful first experiment: {dict(starting='set a two-minute opening step',focus='try one distraction-light focus block',pacing='plan only the next three priorities',asking='send one specific request for feedback').get(answers.get('growth'), 'choose one small experiment for this week')}","A growth edge is a skill to practice, not a flaw."]},
    ]
    dimensions = [
        {"label":"Focus rhythm","score":min(100, round(profile.focus_minutes/90*100))},
        {"label":"Starting ease","score":100-profile.start_friction},
        {"label":"Structure","score":profile.structure},
        {"label":"Social energy","score":profile.social_energy},
        {"label":"Big-picture lens","score":profile.info_style},
        {"label":"Change sensitivity","score":profile.stress_sensitivity},
        {"label":"Daily capacity","score":min(100, round(profile.daily_focus_cap/300*100))},
        {"label":"Recovery buffer","score":min(100, round(float(profile.buffer_bonus)*500))},
    ]
    return Response({"type_code":profile.type_code,"branches":branches,"dimensions":dimensions,"answers":answers,"disclaimer":"A changing, self-reported map for planning and reflection. Scores describe planning preferences, not ability, worth, or a psychological assessment."})

def proposal_state_fingerprint(user, kind, payload):
    state = {"kind": kind}
    if kind == "goal_plan":
        goal = Goal.objects.filter(pk=payload.get("goal_id"), user=user).first()
        state["goal"] = None if not goal else [str(goal.pk), goal.status, goal.updated_at.isoformat()]
        state["tasks"] = list(Task.objects.filter(goal_id=payload.get("goal_id")).order_by("pk").values_list("id", "status", "updated_at"))
    elif kind == "schedule":
        task_ids = [item.get("task_id") for item in payload.get("blocks", [])]
        state["tasks"] = list(Task.objects.filter(pk__in=task_ids, goal__user=user).order_by("pk").values_list("id", "status", "updated_at"))
        state["blocks"] = list(ScheduleBlock.objects.filter(user=user, task_id__in=task_ids, status="planned").order_by("pk").values_list("id", "start_at", "end_at", "status", "updated_at"))
    elif kind == "reschedule":
        block = ScheduleBlock.objects.filter(pk=payload.get("block_id"), user=user).first()
        state["block"] = None if not block else [block.pk, block.status, block.start_at.isoformat(), block.end_at.isoformat(), block.updated_at.isoformat()]
        task = Task.objects.filter(pk=payload.get("task_id"), goal__user=user).first()
        state["task"] = None if not task else [str(task.pk), task.status, task.updated_at.isoformat()]
    elif kind == "plan_edit":
        goal = Goal.objects.filter(pk=payload.get("goal_id"), user=user).first()
        state["goal"] = None if not goal else str(goal.pk)
        action = payload.get("action", {})
        if action.get("type") == "update_task":
            task = Task.objects.filter(pk=action.get("task_id"), goal=goal).first() if goal else None
            state["task"] = None if not task else [str(task.pk), task.updated_at.isoformat(), task.status]
        elif action.get("type") == "move_block":
            block = ScheduleBlock.objects.filter(pk=action.get("block_id"), user=user, task__goal=goal).first() if goal else None
            state["block"] = None if not block else [str(block.pk), block.status, block.start_at.isoformat(), block.end_at.isoformat(), block.updated_at.isoformat()]
    encoded = json.dumps(state, sort_keys=True, default=str, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()

def create_proposal(user, **fields):
    proposal = PlanProposal.objects.create(user=user, **fields)
    proposal.fingerprint = proposal_state_fingerprint(user, proposal.kind, proposal.payload)
    proposal.save(update_fields=["fingerprint"])
    return proposal

@api_view(["POST"])
@permission_classes([AllowAny])
def register(request):
    s = RegisterSerializer(data=request.data); s.is_valid(raise_exception=True)
    with transaction.atomic():
        user = s.save(); MindProfile.objects.create(user=user)
    login(request, user)
    from .authentication import issue_bearer_token
    return Response({"user": {"id": str(user.id), "email": user.email, "first_name": user.first_name}, "onboarding_complete": False, "bearer_token": issue_bearer_token(user)}, status=201)

@api_view(["POST"])
@permission_classes([AllowAny])
def login_view(request):
    s = LoginSerializer(data=request.data)
    if not s.is_valid(): return Response({"error": {"code": "invalid_credentials", "message": "Invalid email or password"}}, status=401)
    user = s.validated_data["user"]
    profile, _ = MindProfile.objects.get_or_create(user=user)
    login(request, user)
    from .authentication import issue_bearer_token
    return Response({"user": {"id": str(user.id), "email": user.email, "first_name": user.first_name}, "onboarding_complete": bool(profile.completed_at), "bearer_token": issue_bearer_token(user)})

@api_view(["POST"])
def logout_view(request): logout(request); return Response(status=204)

@api_view(["GET"])
def me(request): return Response({"id": str(request.user.id), "email": request.user.email, "first_name": request.user.first_name, "onboarding_complete": bool(getattr(request.user.mind_profile, "completed_at", None))})

@api_view(["GET", "PATCH"])
def profile(request):
    p = request.user.mind_profile
    if request.method == "PATCH":
        s = ProfileSerializer(p, data=request.data, partial=True); s.is_valid(raise_exception=True); s.save()
    data = dict(ProfileSerializer(p).data)
    data["insights"] = [{"id":item.pk,"field":item.field,"old_value":item.old_value,"new_value":item.new_value,"rule_code":item.rule_code,"reason":item.reason,"evidence":item.evidence,"created_at":item.created_at,"undone_at":item.undone_at} for item in ProfileInsight.objects.filter(user=request.user)[:20]]
    return Response(data)

class GoalViewSet(viewsets.ModelViewSet):
    serializer_class = GoalSerializer
    def get_queryset(self): return Goal.objects.filter(user=self.request.user).prefetch_related("tasks")
    def perform_create(self, serializer): serializer.save(user=self.request.user)
    @action(detail=True, methods=["get", "post"])
    def assistant(self, request, pk=None):
        goal = self.get_object()
        if request.method == "GET":
            messages = list(goal.messages.filter(user=request.user).order_by("-created_at", "-id")[:60])
            messages.reverse()
            pending = PlanProposal.objects.filter(user=request.user, kind="plan_edit", status="pending", payload__goal_id=str(goal.id), expires_at__gt=timezone.now()).order_by("-created_at").first()
            return Response({"messages": [{"role": m.role, "text": m.text, "created_at": m.created_at} for m in messages], "proposal": ProposalSerializer(pending).data if pending else None})
        text = str(request.data.get("message", "")).strip()
        if not text or len(text) > 2000:
            return Response({"error": {"code": "validation_error", "message": "Message must be between 1 and 2,000 characters."}}, status=400)
        PlanMessage.objects.create(goal=goal, user=request.user, role="user", text=text)
        tasks = list(goal.tasks.all().order_by("order", "created_at"))
        blocks = list(ScheduleBlock.objects.filter(user=request.user, task__goal=goal, status="planned").select_related("task").order_by("start_at"))
        history = [{"role": m.role, "text": m.text} for m in goal.messages.filter(user=request.user).order_by("-created_at", "-id")[:12]][::-1]
        mind, _ = mind_context(request.user)
        snapshot = {"goal": {"title": goal.title, "why": goal.why}, "tasks": [{"id": str(t.id), "title": t.title, "notes": t.notes, "minutes": t.est_minutes, "status": t.status} for t in tasks], "scheduled_sessions": [{"id": str(b.id), "task": b.task.title, "start": b.start_at.isoformat(), "end": b.end_at.isoformat()} for b in blocks]}
        reply = "I can help you work through this plan. What part should we focus on first?"
        action_result = None
        mode = "offline"
        try:
            generated = generate_json(
                system="You are MindWeave's plan-specific agent. Answer questions about this goal and its schedule with concrete, profile-aware advice. Return an action only when the user's latest message clearly asks for a specific change. Never change another goal, invent task/session IDs, delete data, or claim a change already happened. Supported actions: none; update_task with task_id and optional title/notes/est_minutes; move_block with block_id and ISO-8601 start_at/end_at. Do not use actions for advice/questions or ambiguous requests. Requested actions are presented as a proposal; the user must approve it before anything changes. Reply naturally, explain why the change may fit this user, and mention tradeoffs or limitations.",
                prompt=f"Mind profile (self-reports): {json.dumps(mind, ensure_ascii=False)[:3500]}\nCurrent plan: {json.dumps(snapshot, ensure_ascii=False)[:5000]}\nRecent plan conversation: {json.dumps(history, ensure_ascii=False)[:3500]}\nNewest message: {text}",
                schema={"type":"object","properties":{"reply":{"type":"string"},"action":{"type":"object","properties":{"type":{"type":"string","enum":["none","update_task","move_block"]},"task_id":{"type":"string"},"block_id":{"type":"string"},"title":{"type":"string"},"notes":{"type":"string"},"est_minutes":{"type":"integer"},"start_at":{"type":"string"},"end_at":{"type":"string"}},"required":["type"],"additionalProperties":False}},"required":["reply","action"],"additionalProperties":False}, max_output_tokens=500)
            candidate = generated.get("reply")
            if isinstance(candidate, str) and candidate.strip(): reply = candidate.strip()[:2500]
            intent = generated.get("action") if isinstance(generated.get("action"), dict) else {}
            kind = intent.get("type")
            if kind == "update_task":
                task = next((t for t in tasks if str(t.id) == intent.get("task_id")), None)
                requested = set(intent) & {"title", "notes", "est_minutes"}
                valid = task and requested and all((key == "title" and isinstance(intent[key], str) and bool(intent[key].strip())) or (key == "notes" and isinstance(intent[key], str)) or (key == "est_minutes" and type(intent[key]) is int and 5 <= intent[key] <= 180) for key in requested)
                if valid:
                    sanitized = {"type": "update_task", "task_id": str(task.id)}
                    if "title" in requested: sanitized["title"] = intent["title"].strip()[:160]
                    if "notes" in requested: sanitized["notes"] = intent["notes"][:1000]
                    if "est_minutes" in requested: sanitized["est_minutes"] = intent["est_minutes"]
                    action_result = sanitized
                else: reply = "I couldn't apply that edit safely. Please identify a step and specify its title, details, or a duration between 5 and 180 minutes."
            elif kind == "move_block":
                from django.utils.dateparse import parse_datetime
                block = next((b for b in blocks if str(b.id) == intent.get("block_id") and not b.locked), None)
                start = parse_datetime(intent.get("start_at", "")) if isinstance(intent.get("start_at"), str) else None
                end = parse_datetime(intent.get("end_at", "")) if isinstance(intent.get("end_at"), str) else None
                if block and start and end and timezone.is_aware(start) and timezone.is_aware(end) and end > start and end-start <= timedelta(hours=3):
                    collision = ScheduleBlock.objects.filter(user=request.user, status="planned", start_at__lt=end, end_at__gt=start).exclude(pk=block.pk).exists()
                    if not collision and start > timezone.now():
                        action_result = {"type": "move_block", "block_id": str(block.id), "start_at": start.isoformat(), "end_at": end.isoformat()}
                    else: reply = "I couldn't move that session because the time has passed or overlaps another planned session. Suggest a free future time and I'll try again."
                else: reply = "I couldn't match that request to an unlocked session and a valid future time. Tell me which session and its new start time."
            mode = "vertex"
        except (VertexUnavailable, ValueError, TypeError):
            mode = "vertex-fallback" if active_provider() == "vertex" else "offline"
        pending_proposal = None
        if action_result:
            target_task = next((t for t in tasks if str(t.id) == action_result.get("task_id")), None)
            target_block = next((b for b in blocks if str(b.id) == action_result.get("block_id")), None)
            if action_result["type"] == "update_task":
                changes = []
                if "title" in action_result: changes.append("rename it to “" + action_result["title"] + "”")
                if "notes" in action_result: changes.append("update its details")
                if "est_minutes" in action_result: changes.append("set it to " + str(action_result["est_minutes"]) + " minutes")
                summary = "For “" + target_task.title + "”, " + " and ".join(changes)
            else:
                new_start = parse_datetime(action_result["start_at"])
                summary = "Move “" + target_block.task.title + "” to " + timezone.localtime(new_start).strftime("%a, %b %d at %I:%M %p")
            pending_proposal = create_proposal(request.user, kind="plan_edit", summary=summary, payload={"goal_id": str(goal.id), "action": action_result}, preview={"action": action_result}, expires_at=timezone.now()+timedelta(minutes=30))
            action_result = ProposalSerializer(pending_proposal).data
            reply = reply[:2200] + " Review the proposed change below; nothing changes until you approve it."
        PlanMessage.objects.create(goal=goal, user=request.user, role="assistant", text=reply)
        return Response({"reply": reply, "action": action_result, "llm_mode": mode})
    @action(detail=True, methods=["post"])
    def draft_plan(self, request, pk=None):
        goal = self.get_object(); profile = request.user.mind_profile
        details = str(request.data.get("details", goal.why)).strip()[:3000]
        mind, personalization = mind_context(request.user)
        titles = [f"Write down what finished means for {goal.title}", f"Complete one small first action for {goal.title}", f"Build the next concrete part of {goal.title}", f"Check the result and name the next step for {goal.title}"]
        estimate = min(profile.focus_minutes, profile.max_task_minutes)
        tasks = [{"title": x, "est_minutes": estimate, "cognitive_load": 2, "priority": 2, "fit_reason": f"Kept near your {profile.focus_minutes}-minute focus rhythm as a manageable starting point."} for x in titles]
        provider = "offline"; provider_attempted = active_provider()
        try:
            generated = generate_json(
                system="You are a personal planning agent. Draft four specific, non-duplicative tasks that directly advance the user's goal. Return only the requested JSON. Use the person's stated constraints and planning preferences visibly: fit task size to their focus rhythm and starting friction, choose a useful sequence for their structure preference, and reflect their motivation and scenario answers. The first task must be an easy, concrete start. Use details as requirements, not decoration. Avoid generic labels such as 'make progress' or 'review'; include a clear action and finish condition. Do not invent dates or schedule times. Treat profile scores as rough self-reports, never diagnoses.",
                prompt=f"Goal: {goal.title}\nCategory: {goal.category}\nUser's extra details and time constraints: {details or 'No additional constraints given.'}\nPlanning profile and reflections (JSON): {json.dumps(mind, ensure_ascii=False)[:5000]}\nMaximum minutes per task: {profile.max_task_minutes}\nCreate exactly 4 tasks. Make each task title concrete enough that the user knows what to do and how to tell they are done.",
                schema={"type":"object","properties":{"tasks":{"type":"array","minItems":4,"maxItems":4,"items":{"type":"object","properties":{"title":{"type":"string"},"est_minutes":{"type":"integer"},"cognitive_load":{"type":"integer"},"fit_reason":{"type":"string"}},"required":["title","est_minutes","cognitive_load","fit_reason"],"additionalProperties":False}}},"required":["tasks"],"additionalProperties":False},
                max_output_tokens=450,
            )
            candidate = generated.get("tasks")
            if not isinstance(candidate, list) or len(candidate) != 4:
                raise ValueError("Task plan must contain four steps.")
            cleaned = []
            for item in candidate:
                title = item.get("title") if isinstance(item, dict) else None
                minutes = item.get("est_minutes") if isinstance(item, dict) else None
                load = item.get("cognitive_load") if isinstance(item, dict) else None
                fit_reason = item.get("fit_reason") if isinstance(item, dict) else None
                if not isinstance(title, str) or not title.strip() or type(minutes) is not int or type(load) is not int:
                    raise ValueError("Task fields are invalid.")
                if not isinstance(fit_reason, str) or not fit_reason.strip():
                    fit_reason = f"Sized to your {profile.focus_minutes}-minute focus rhythm and {profile.max_task_minutes}-minute task limit."
                cleaned.append({"title": title.strip()[:160], "est_minutes": max(5, min(profile.max_task_minutes, minutes)), "cognitive_load": max(1, min(3, load)), "priority": 2, "fit_reason": fit_reason.strip()[:220]})
            tasks = cleaned
            provider = "vertex"
        except (VertexUnavailable, ValueError, TypeError):
            provider = "vertex-fallback" if provider_attempted == "vertex" else "offline"
        p = create_proposal(request.user, kind="goal_plan", summary=f"A plan shaped around {goal.title}", payload={"goal_id": str(goal.id), "tasks": tasks, "details": details, "personalization": personalization}, preview={"added": tasks}, expires_at=timezone.now()+timedelta(minutes=30))
        result = ProposalSerializer(p).data; result["llm_mode"] = provider
        return Response(result, status=201)

class TaskViewSet(viewsets.ModelViewSet):
    serializer_class = TaskSerializer
    def get_queryset(self): return Task.objects.filter(goal__user=self.request.user)
    def perform_create(self, serializer): serializer.save(goal=Goal.objects.get(pk=self.request.data["goal"], user=self.request.user))

class BlockViewSet(viewsets.ModelViewSet):
    serializer_class = BlockSerializer; http_method_names = ["get", "patch", "head", "options"]
    def get_queryset(self):
        blocks = ScheduleBlock.objects.filter(user=self.request.user).select_related("task", "task__goal")
        month = self.request.query_params.get("month")
        goal_id = self.request.query_params.get("goal")
        if goal_id:
            blocks = blocks.filter(task__goal_id=goal_id, task__goal__user=self.request.user)
        if month:
            from datetime import date
            try:
                year, number = map(int, month.split("-"))
                start = date(year, number, 1)
                end = date(year + (number == 12), 1 if number == 12 else number + 1, 1)
            except (ValueError, TypeError):
                return blocks.none()
            blocks = blocks.filter(start_at__date__gte=start, start_at__date__lt=end)
        return blocks

@api_view(["POST"])
def propose_schedule(request):
    p = request.user.mind_profile; goals = Goal.objects.filter(user=request.user, status="active")
    if request.data.get("goal_id"): goals = goals.filter(id=request.data["goal_id"])
    ep = EngineProfile(p.focus_minutes, p.start_friction, p.structure, p.stress_sensitivity, p.chronotype, p.daily_focus_cap, float(p.buffer_bonus))
    tasks = list(Task.objects.filter(goal__in=goals, status__in=["todo", "in_progress"]))
    blocks, unplaced = schedule(now=timezone.now(), tasks=tasks, profile=ep)
    proposed_blocks = [{"task_id": str(x["task"].id), "start_at": x["start_at"].isoformat(), "end_at": x["end_at"].isoformat(), "technique": x["technique"], "reasons": x["reasons"]} for x in blocks]
    details = str(request.data.get("details", "")).strip()[:1000]
    provider = "offline"
    if details and proposed_blocks:
        try:
            generated = generate_json(
                system="Adjust only the proposed session times to honor the user's schedule instruction. Do not add, remove, or split sessions. Keep every task_id and exact session duration unchanged. Return valid future ISO-8601 timestamps with timezone offsets, all within seven days. Never overlap sessions.",
                prompt=f"Current proposed sessions: {json.dumps(proposed_blocks)}\nUser timezone: {p.timezone}\nUser's requested schedule change: {details}\nCurrent time: {timezone.now().isoformat()}",
                schema={"type":"object","properties":{"blocks":{"type":"array","minItems":len(proposed_blocks),"maxItems":len(proposed_blocks),"items":{"type":"object","properties":{"task_id":{"type":"string"},"start_at":{"type":"string"},"end_at":{"type":"string"}},"required":["task_id","start_at","end_at"],"additionalProperties":False}}},"required":["blocks"],"additionalProperties":False},
                max_output_tokens=min(900, 180 + 90 * len(proposed_blocks)),
            )
            candidate = generated.get("blocks")
            from django.utils.dateparse import parse_datetime
            expected = sorted((item["task_id"], (parse_datetime(item["end_at"])-parse_datetime(item["start_at"])).total_seconds()) for item in proposed_blocks)
            now = timezone.now(); limit = now + timedelta(days=7)
            normalized = []
            for item in candidate:
                start, end = parse_datetime(item["start_at"]), parse_datetime(item["end_at"])
                if not start or not end or not timezone.is_aware(start) or not timezone.is_aware(end) or start <= now or end <= start or end > limit:
                    raise ValueError("Invalid schedule time.")
                original = next((slot for slot in proposed_blocks if slot["task_id"] == item["task_id"] and (parse_datetime(slot["end_at"])-parse_datetime(slot["start_at"])).total_seconds() == (end-start).total_seconds()), None)
                if not original: raise ValueError("A session duration or task changed.")
                normalized.append({**original, "start_at": start.isoformat(), "end_at": end.isoformat()})
            if sorted((slot["task_id"], (parse_datetime(slot["end_at"])-parse_datetime(slot["start_at"])).total_seconds()) for slot in normalized) != expected:
                raise ValueError("The session set changed.")
            ordered = sorted(normalized, key=lambda slot: slot["start_at"])
            if any(parse_datetime(a["end_at"]) > parse_datetime(b["start_at"]) for a,b in zip(ordered, ordered[1:])):
                raise ValueError("Sessions overlap.")
            candidate_task_ids = [slot["task_id"] for slot in proposed_blocks]
            for slot in normalized:
                if ScheduleBlock.objects.filter(user=request.user, status="planned", start_at__lt=slot["end_at"], end_at__gt=slot["start_at"]).exclude(task_id__in=candidate_task_ids).exists():
                    raise ValueError("A proposed time conflicts with another goal.")
            proposed_blocks = normalized; provider = "vertex"
        except VertexUnavailable:
            return Response({"error":{"code":"schedule_ai_unavailable","message":"Google AI could not refine these times. The original schedule draft is still available."}}, status=503)
        except (ValueError, TypeError, KeyError, AttributeError):
            return Response({"error":{"code":"schedule_refinement_invalid","message":"Google AI couldn't produce a safe schedule for that instruction. Try a clearer time window."}}, status=422)
    payload = {"goal_id": str(request.data.get("goal_id")) if request.data.get("goal_id") else None, "details": details, "blocks": proposed_blocks, "unplaced": [{"task_id": str(x["task"].id), "minutes": x["minutes"], "reason": x["reason"]} for x in unplaced]}
    proposal = create_proposal(request.user, kind="schedule", summary=f"Place {len(blocks)} sessions around your energy", payload=payload, preview={"added": payload["blocks"]}, expires_at=timezone.now()+timedelta(minutes=30))
    result = ProposalSerializer(proposal).data; result["llm_mode"] = provider
    return Response(result, status=201)


@api_view(["POST"])
def interpret_goal_voice(request):
    encoded = request.data.get("audio")
    mime_type = request.data.get("mime_type")
    if not isinstance(encoded, str) or len(encoded) > 1_900_000:
        return Response({"error": {"code": "invalid_audio", "message": "Recording is too large. Keep voice notes under 90 seconds and try again."}}, status=400)
    if mime_type not in {"audio/webm", "audio/webm;codecs=opus", "audio/ogg", "audio/mp4", "audio/wav"}:
        return Response({"error": {"code": "invalid_audio", "message": "This browser audio format is not supported."}}, status=400)
    try:
        audio = base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError):
        return Response({"error": {"code": "invalid_audio", "message": "The recording could not be read. Please record it again."}}, status=400)
    if not audio or len(audio) > 1_400_000:
        return Response({"error": {"code": "invalid_audio", "message": "Recording is empty or too large. Keep voice notes under 90 seconds."}}, status=400)
    try:
        parsed = generate_audio_json(
            prompt="Listen to the user's voice note. Identify the main goal and extract their complete situation, constraints, deadlines, available time, and any relevant context. Preserve the user's specifics; do not invent details. If the user speaks another language, understand it and return the goal title and details in English. Make the title a concise topic, and put the fuller first-person situation into details. Choose one category from educational, health, career, personal. Return JSON only.",
            audio=audio,
            mime_type=mime_type.split(";")[0],
            schema={"type": "object", "properties": {"title": {"type": "string"}, "details": {"type": "string"}, "category": {"type": "string", "enum": ["educational", "health", "career", "personal"]}}, "required": ["title", "details", "category"], "additionalProperties": False},
            max_output_tokens=650,
        )
        title = parsed.get("title"); details = parsed.get("details"); category = parsed.get("category")
        if not isinstance(title, str) or not title.strip() or not isinstance(details, str) or category not in {"educational", "health", "career", "personal"}:
            raise ValueError("Invalid goal interpretation.")
        return Response({"title": title.strip()[:120], "details": details.strip()[:3000], "category": category, "provider": "vertex"})
    except VertexUnavailable:
        return Response({"error": {"code": "voice_ai_unavailable", "message": "Google voice understanding is unavailable right now. Check the Vertex AI setup, then try again or type your goal."}}, status=503)
    except (TypeError, ValueError):
        return Response({"error": {"code": "voice_not_understood", "message": "I couldn't confidently identify your goal. Try speaking a little slower, or type it instead."}}, status=422)

@api_view(["POST"])
def proposal_accept(request, pk):
    with transaction.atomic():
        proposal = PlanProposal.objects.select_for_update().filter(pk=pk, user=request.user).first()
        if not proposal: return Response({"error":{"code":"not_found","message":"Proposal not found."}}, status=404)
        if proposal.status != "pending": return Response({"error": {"code": "already_resolved", "message": "This proposal is already resolved."}}, status=409)
        if proposal.expires_at <= timezone.now():
            proposal.status = "expired"; proposal.save(update_fields=["status"])
            return Response({"error":{"code":"expired","message":"This proposal expired. Please prepare a fresh plan."}}, status=410)
        current_fingerprint = proposal_state_fingerprint(request.user, proposal.kind, proposal.payload)
        if proposal.fingerprint and proposal.fingerprint != current_fingerprint:
            return Response({"error":{"code":"stale_proposal","message":"Your plan changed after this proposal was prepared. Refresh it before accepting."}}, status=409)
        if proposal.kind == "goal_plan":
            goal = Goal.objects.get(pk=proposal.payload["goal_id"], user=request.user)
            for i, item in enumerate(proposal.payload["tasks"]): Task.objects.create(goal=goal, title=item["title"], est_minutes=item["est_minutes"], cognitive_load=item["cognitive_load"], priority=item["priority"], order=i)
        elif proposal.kind == "reschedule":
            old = ScheduleBlock.objects.get(pk=proposal.payload["block_id"], user=request.user)
            old.status = "superseded"; old.save(update_fields=["status", "updated_at"])
            task = Task.objects.get(pk=proposal.payload["task_id"], goal__user=request.user)
            moved = proposal.payload.get("mode") == "move_tired_day"
            ScheduleBlock.objects.create(user=request.user, task=task, start_at=proposal.payload["start_at"], end_at=proposal.payload["end_at"], kind=old.kind if moved else "opener", technique=old.technique if moved else "microstart", reasons=[{"code": "LOW_ENERGY_MOVE" if moved else "MICRO_START", "text": "You reported low energy, so this session moves to a gentler day." if moved else "A concrete five-minute opener makes the next action easier to begin."}])
        elif proposal.kind == "plan_edit":
            goal = Goal.objects.get(pk=proposal.payload["goal_id"], user=request.user)
            action = proposal.payload["action"]
            if action.get("type") == "update_task":
                task = Task.objects.get(pk=action["task_id"], goal=goal)
                for field in ("title", "notes", "est_minutes"):
                    if field in action: setattr(task, field, action[field])
                task.save()
            elif action.get("type") == "move_block":
                block = ScheduleBlock.objects.get(pk=action["block_id"], user=request.user, task__goal=goal, locked=False, status="planned")
                from django.utils.dateparse import parse_datetime
                start, end = parse_datetime(action["start_at"]), parse_datetime(action["end_at"])
                if not start or not end or not timezone.is_aware(start) or not timezone.is_aware(end) or end <= start or end-start > timedelta(hours=3) or start <= timezone.now():
                    return Response({"error": {"code": "invalid_edit", "message": "That session time is no longer valid. Please request another time."}}, status=400)
                overlap = ScheduleBlock.objects.select_for_update().filter(user=request.user, status="planned", start_at__lt=end, end_at__gt=start).exclude(pk=block.pk).exists()
                if overlap:
                    return Response({"error": {"code": "time_conflict", "message": "Another session now overlaps that time. Please suggest a different slot."}}, status=409)
                block.start_at = start; block.end_at = end; block.source = "user"
                block.save(update_fields=["start_at", "end_at", "source", "updated_at"])
        else:
            for item in proposal.payload["blocks"]:
                if ScheduleBlock.objects.filter(user=request.user, task_id=item["task_id"], status="planned", start_at=item["start_at"], end_at=item["end_at"]).exists():
                    continue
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
    return Response({"greeting": f"Good day, {request.user.first_name}.", "coach_line": "One small start is enough today.", "goals": GoalSerializer(goals, many=True).data, "today": BlockSerializer(blocks, many=True).data, "llm_mode": active_provider()})

@api_view(["POST"])
def lens_compare(request):
    goal = Goal.objects.get(pk=request.data.get("goal_id"), user=request.user)
    tasks = list(goal.tasks.filter(status__in=["todo", "in_progress"]))
    me = request.user.mind_profile
    left = EngineProfile(me.focus_minutes, me.start_friction, me.structure, me.stress_sensitivity, me.chronotype, me.daily_focus_cap, float(me.buffer_bonus))
    right = EngineProfile(60, 15, 85, 20, "lark", 240)
    def preview(profile):
        blocks, _ = schedule(now=timezone.now(), tasks=tasks, profile=profile, horizon_days=7)
        return [{"start_at": b["start_at"].isoformat(), "end_at": b["end_at"].isoformat(), "task": b["task"].title, "technique": b["technique"]} for b in blocks]
    return Response({"left": {"label": "You", "params": {"focus_minutes": left.focus_minutes, "technique": __import__("core.engine", fromlist=["technique"]).technique(left)[0], "chronotype": left.chronotype}, "blocks": preview(left)}, "right": {"label": "Hassan · demo mind", "params": {"focus_minutes": right.focus_minutes, "technique": __import__("core.engine", fromlist=["technique"]).technique(right)[0], "chronotype": right.chronotype}, "blocks": preview(right)}, "differences": [{"key": "focus_minutes", "left": left.focus_minutes, "right": right.focus_minutes}, {"key": "technique", "left": __import__("core.engine", fromlist=["technique"]).technique(left)[0], "right": "deep_block"}]})

@api_view(["GET", "POST"])
def coach_messages(request):
    if request.method == "GET":
        messages = CoachMessage.objects.filter(user=request.user).order_by("created_at")[:30]
        return Response({"messages": [{"role": m.role, "text": m.text, "created_at": m.created_at} for m in messages], "llm_mode": active_provider()})
    text = str(request.data.get("message", "")).strip()
    if not text or len(text) > 2000: return Response({"error": {"code": "validation_error", "message": "Message must be between 1 and 2,000 characters."}}, status=400)
    CoachMessage.objects.create(user=request.user, role="user", text=text)
    profile = request.user.mind_profile
    mind, _ = mind_context(request.user)
    history = [{"role": item.role, "text": item.text} for item in reversed(list(CoachMessage.objects.filter(user=request.user).order_by("-created_at")[:10]))]
    style = profile.coaching_style
    reply = "Let's take the part that matters most to you first. What outcome would feel useful right now?"
    provider_used = "offline"; provider_attempted = active_provider()
    try:
        generated = generate_json(
            system=f"You are MindWeave, a thoughtful general-purpose personal coach. This is an open conversation, not a task bot: respond to whatever life problem, decision, feeling, or question the person brings, whether or not it relates to a goal or schedule. Use the person's profile, active goal/task details, and conversation context to make advice concrete and noticeably tailored. Avoid canned reassurance and generic productivity slogans. Give one or two practical options, explain briefly why they may fit this person, and say when they may not fit. Do not diagnose, overstate certainty, or assume the person wants a task changed. Ask at most one useful follow-up if needed. Coaching tone preference: {style}. Return JSON with one natural reply string under 900 characters.",
            prompt=f"Relevant personal planning context (user-owned self-reports and learned patterns; use only what helps): {json.dumps(mind, ensure_ascii=False)[:5000]}\nRecent conversation: {json.dumps(history, ensure_ascii=False)[:5000]}\nRespond to the newest message with empathy and useful, tailored reasoning.",
            schema={"type":"object","properties":{"reply":{"type":"string"}},"required":["reply"],"additionalProperties":False},
            max_output_tokens=320,
        )
        model_reply = generated.get("reply")
        if isinstance(model_reply, str) and model_reply.strip():
            reply = model_reply.strip()[:900]
            provider_used = "vertex"
    except (VertexUnavailable, ValueError, TypeError):
        pass
    coach = CoachMessage.objects.create(user=request.user, role="coach", text=reply)
    response_mode = provider_used if provider_used == "vertex" else "vertex-fallback" if provider_attempted == "vertex" else "offline"
    proposal = None
    if any(word in text.lower() for word in ("tired", "low energy", "exhausted", "no energy")):
        block = ScheduleBlock.objects.filter(user=request.user, status="planned", locked=False, start_at__gt=timezone.now()).select_related("task").order_by("start_at").first()
        if block:
            duration = block.end_at - block.start_at
            local_start = timezone.localtime(block.start_at)
            target = local_start + timedelta(days=1)
            target_start = target.replace(hour=local_start.hour, minute=local_start.minute, second=0, microsecond=0)
            target_end = target_start + duration
            if not timezone.is_aware(target_start):
                target_start = timezone.make_aware(target_start)
                target_end = target_start + duration
            if not ScheduleBlock.objects.filter(user=request.user, status="planned", start_at__lt=target_end, end_at__gt=target_start).exclude(pk=block.pk).exists():
                proposal = create_proposal(request.user, kind="reschedule", summary=f"Move “{block.task.title}” to tomorrow at {timezone.localtime(target_start).strftime('%I:%M %p')}", payload={"block_id": block.pk, "task_id": block.task_id, "start_at": target_start.isoformat(), "end_at": target_end.isoformat(), "mode": "move_tired_day"}, preview={"move": {"block_id": block.pk, "start_at": target_start.isoformat(), "end_at": target_end.isoformat()}}, expires_at=timezone.now()+timedelta(minutes=30))
    return Response({"reply": {"id": coach.id, "text": reply}, "llm_mode": response_mode, "blocker": "tired" if proposal else None, "proposal": ProposalSerializer(proposal).data if proposal else None, "run": {"provider": provider_used, "status": "ok" if provider_used == "vertex" else "fallback", "steps": [{"tool": "retrieve_personal_context", "summary": "Used relevant profile and learning signals"}, {"tool": "coach_in_open_conversation", "summary": "Prepared tailored guidance without changing the plan"}]}})

@api_view(["POST"])
def check_in(request, pk):
    block = ScheduleBlock.objects.get(pk=pk, user=request.user)
    now = timezone.now()
    if now < block.start_at-timedelta(minutes=15): return Response({"error":{"code":"too_early","message":"Check in opens 15 minutes before this session."}}, status=400)
    if now > block.end_at+timedelta(hours=48): return Response({"error":{"code":"checkin_closed","message":"Check-ins can be edited for up to 48 hours after a session."}}, status=400)
    outcome = request.data.get("outcome")
    if not isinstance(outcome, str) or outcome not in {"done", "partial", "skipped"}: return Response({"error": {"code": "validation_error", "message": "Outcome must be done, partial or skipped."}}, status=400)
    blocker = request.data.get("blocker", "")
    if not isinstance(blocker, str) or blocker not in {"", "overwhelmed", "unclear", "distracted", "tired", "interrupted", "perfectionism", "bored", "too_hard"}: return Response({"error":{"code":"validation_error","message":"Choose a listed blocker or leave it blank."}}, status=400)
    energy = request.data.get("energy")
    if energy is not None and (type(energy) is not int or not 1 <= energy <= 5): return Response({"error":{"code":"validation_error","message":"Energy must be a whole number from 1 to 5."}}, status=400)
    note = str(request.data.get("note", ""))[:500]
    temporary_pattern = bool(request.data.get("temporary_pattern", False))
    CheckIn.objects.update_or_create(block=block, defaults={"user": request.user, "outcome": outcome, "blocker": blocker, "note": note, "energy": energy, "temporary_pattern": temporary_pattern})
    block.status = "done" if outcome == "done" else "partial" if outcome == "partial" else "missed"; block.save(update_fields=["status", "updated_at"])
    learned = adapt_profile(request.user)
    return Response({"block": BlockSerializer(block).data, "learned": learned})

def adapt_profile(user):
    profile = user.mind_profile
    now = timezone.now()
    focus_checks = [item for item in CheckIn.objects.filter(user=user, block__kind="focus", temporary_pattern=False, block__end_at__gte=now-timedelta(days=30), block__end_at__lte=now).select_related("block").order_by("-created_at") if item.block.end_at-item.block.start_at >= timedelta(minutes=profile.focus_minutes)]
    candidate = None
    if len(focus_checks) >= 6:
        sample = focus_checks[:6]
        completion = sum({"done":1.0,"partial":0.5,"skipped":0.0}[item.outcome] for item in sample) / len(sample)
        if completion < 0.5 and profile.focus_minutes > 15:
            candidate = ("focus_minutes", max(15, profile.focus_minutes-10), "A1_SHORTER", "Recent focus sessions were completed less than half the time on average.", sample)
        elif len(focus_checks) >= 8 and completion >= 0.85:
            sample = focus_checks[:8]
            energies = [item.energy for item in sample if item.energy is not None]
            completion = sum({"done":1.0,"partial":0.5,"skipped":0.0}[item.outcome] for item in sample) / len(sample)
            if len(energies) == 8 and completion >= 0.85 and sum(energies)/len(energies) >= 4 and profile.focus_minutes < 90:
                candidate = ("focus_minutes", min(90, profile.focus_minutes+5), "A2_LONGER", "Recent focus sessions are completing reliably with high reported energy.", sample)
    if candidate is None:
        for blocker, field, delta, rule, reason in [("unclear","max_task_minutes",-15,"A3_SMALLER_TASKS","Unclear steps have repeatedly interrupted recent sessions."),("overwhelmed","buffer_bonus",Decimal("0.05"),"A4_MORE_BUFFER","Overwhelm has repeatedly appeared in recent check-ins.")]:
            recent = list(CheckIn.objects.filter(user=user, blocker=blocker, temporary_pattern=False, created_at__gte=now-timedelta(days=7)).order_by("-created_at")[:3])
            if len(recent) == 3:
                current = getattr(profile, field)
                new = max(30, current+delta) if field == "max_task_minutes" else min(Decimal("0.15"), current+delta)
                if new != current: candidate = (field,new,rule,reason,recent); break
    if candidate is None: return None
    field, new_value, rule, reason, evidence = candidate
    last = ProfileInsight.objects.filter(user=user, field=field).order_by("-created_at").first()
    if last and last.created_at > now-timedelta(days=3): return None
    if last:
        evidence = [item for item in evidence if item.created_at > last.created_at]
        if len(evidence) < (6 if rule == "A1_SHORTER" else 8 if rule == "A2_LONGER" else 3): return None
    old_value = getattr(profile, field)
    setattr(profile, field, new_value); profile.save(update_fields=[field])
    insight = ProfileInsight.objects.create(user=user, field=field, old_value=str(old_value), new_value=str(new_value), rule_code=rule, reason=reason, evidence=[{"checkin_id":item.pk,"outcome":item.outcome,"blocker":item.blocker,"energy":item.energy} for item in evidence])
    return {"id":insight.pk,"field":field,"old_value":insight.old_value,"new_value":insight.new_value,"rule_code":rule,"reason":reason}

@api_view(["POST"])
def undo_insight(request, pk):
    insight = ProfileInsight.objects.filter(pk=pk, user=request.user, undone_at__isnull=True).first()
    if not insight: return Response({"error":{"code":"not_found","message":"Active adaptation not found."}}, status=404)
    with transaction.atomic():
        insight = ProfileInsight.objects.select_for_update().get(pk=pk, user=request.user)
        profile = MindProfile.objects.select_for_update().get(user=request.user)
        if insight.undone_at: return Response({"error":{"code":"already_resolved","message":"This adaptation has already been undone."}}, status=409)
        if str(getattr(profile, insight.field)) != insight.new_value: return Response({"error":{"code":"stale_adaptation","message":"Your profile changed since this adaptation. It was not overwritten."}}, status=409)
        old_value = Decimal(insight.old_value) if insight.field == "buffer_bonus" else int(insight.old_value)
        setattr(profile, insight.field, old_value); profile.save(update_fields=[insight.field])
        insight.undone_at=timezone.now(); insight.save(update_fields=["undone_at"])
    return Response({"id":insight.pk,"undone":True,"field":insight.field,"restored_value":insight.old_value})

@api_view(["GET"])
def impact(request):
    insights = ProfileInsight.objects.filter(user=request.user, undone_at__isnull=True).order_by("created_at")
    results = []
    for insight in insights:
        evidence_ids = [entry.get("checkin_id") for entry in insight.evidence if entry.get("checkin_id")]
        before = list(CheckIn.objects.filter(user=request.user, pk__in=evidence_ids))
        after = list(CheckIn.objects.filter(user=request.user, temporary_pattern=False, created_at__gt=insight.created_at).order_by("created_at")[:12])
        score = lambda rows: round(100 * sum({"done": 1, "partial": .5, "skipped": 0}.get(row.outcome, 0) for row in rows) / len(rows)) if rows else None
        results.append({"id": insight.pk, "rule_code": insight.rule_code, "reason": insight.reason, "field": insight.field, "old_value": insight.old_value, "new_value": insight.new_value, "created_at": insight.created_at, "before": {"count": len(before), "completion": score(before)}, "after": {"count": len(after), "completion": score(after)}, "evidence_count": len(evidence_ids)})
    return Response({"adaptations": results, "checkins": CheckIn.objects.filter(user=request.user, temporary_pattern=False).count(), "note": "Before uses the check-ins that triggered the adaptation; after uses later non-temporary check-ins. Early results are directional, not proof of causation."})

