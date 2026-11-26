from rest_framework import serializers
from .models import User, MindProfile, Goal, Task, ScheduleBlock, PlanProposal

class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=10)
    class Meta: model = User; fields = ["email", "first_name", "password"]
    def create(self, data): return User.objects.create_user(**data)

class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField(); password = serializers.CharField(write_only=True)
    def validate(self, data):
        from django.contrib.auth import authenticate
        user = authenticate(email=data["email"].lower(), password=data["password"])
        if not user: raise serializers.ValidationError("Invalid email or password")
        data["user"] = user; return data

class ProfileSerializer(serializers.ModelSerializer):
    class Meta: model = MindProfile; exclude = ["user"]

class TaskSerializer(serializers.ModelSerializer):
    class Meta: model = Task; fields = ["id", "title", "notes", "est_minutes", "cognitive_load", "is_social", "priority", "order", "due_date", "status"]

class GoalSerializer(serializers.ModelSerializer):
    tasks = TaskSerializer(many=True, read_only=True)
    class Meta: model = Goal; fields = ["id", "title", "why", "category", "horizon", "target_date", "color", "priority", "status", "tasks"]

class BlockSerializer(serializers.ModelSerializer):
    task_title = serializers.CharField(source="task.title", read_only=True)
    goal_title = serializers.CharField(source="task.goal.title", read_only=True)
    class Meta: model = ScheduleBlock; fields = ["id", "task", "task_title", "goal_title", "start_at", "end_at", "kind", "technique", "status", "reasons", "locked", "source"]

class ProposalSerializer(serializers.ModelSerializer):
    class Meta: model = PlanProposal; fields = ["id", "kind", "summary", "payload", "preview", "status", "expires_at"]

