import uuid
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models

class UserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra):
        if not email: raise ValueError("Email is required")
        user = self.model(email=self.normalize_email(email).lower(), **extra)
        user.set_password(password); user.save(using=self._db); return user
    def create_superuser(self, email, password=None, **extra):
        extra.update(is_staff=True, is_superuser=True); return self.create_user(email, password, **extra)

class User(AbstractBaseUser, PermissionsMixin):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(unique=True, max_length=254)
    first_name = models.CharField(max_length=60)
    is_active = models.BooleanField(default=True); is_staff = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True); updated_at = models.DateTimeField(auto_now=True)
    objects = UserManager(); USERNAME_FIELD = "email"
    def save(self, *args, **kwargs): self.email = self.email.lower().strip(); return super().save(*args, **kwargs)

class MindProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="mind_profile")
    reflection_answers = models.JSONField(default=dict, blank=True)
    social_energy = models.PositiveSmallIntegerField(default=50); info_style = models.PositiveSmallIntegerField(default=50)
    decision_style = models.PositiveSmallIntegerField(default=50); structure = models.PositiveSmallIntegerField(default=50)
    stress_sensitivity = models.PositiveSmallIntegerField(default=50); start_friction = models.PositiveSmallIntegerField(default=50)
    type_code = models.CharField(max_length=4, default="INFP"); chronotype = models.CharField(max_length=10, default="middle")
    focus_minutes = models.PositiveSmallIntegerField(default=25); coaching_style = models.CharField(max_length=10, default="balanced")
    motivation = models.CharField(max_length=20, default="progress"); environment = models.CharField(max_length=20, default="moderate")
    city = models.CharField(max_length=80, blank=True); timezone = models.CharField(max_length=64, default="UTC")
    wake_time = models.TimeField(default="07:00"); sleep_time = models.TimeField(default="23:00")
    daily_focus_cap = models.PositiveSmallIntegerField(default=180); completed_at = models.DateTimeField(null=True, blank=True)
    buffer_bonus = models.DecimalField(max_digits=3, decimal_places=2, default=0); max_task_minutes = models.PositiveSmallIntegerField(default=90)

class Goal(models.Model):
    COLORS = [(x, x) for x in ["marigold", "teal", "coral", "plum", "sky", "moss"]]
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="goals"); title = models.CharField(max_length=120)
    why = models.CharField(max_length=3000, blank=True); category = models.CharField(max_length=20, default="personal")
    horizon = models.CharField(max_length=10, default="month"); target_date = models.DateField(null=True, blank=True)
    color = models.CharField(max_length=20, choices=COLORS, default="teal"); priority = models.PositiveSmallIntegerField(default=2)
    status = models.CharField(max_length=12, default="active"); created_at = models.DateTimeField(auto_now_add=True); updated_at = models.DateTimeField(auto_now=True)

class Task(models.Model):
    goal = models.ForeignKey(Goal, on_delete=models.CASCADE, related_name="tasks"); title = models.CharField(max_length=160)
    notes = models.CharField(max_length=1000, blank=True); est_minutes = models.PositiveSmallIntegerField(default=25)
    cognitive_load = models.PositiveSmallIntegerField(default=2); is_social = models.BooleanField(default=False); priority = models.PositiveSmallIntegerField(default=2)
    order = models.PositiveIntegerField(default=0); due_date = models.DateField(null=True, blank=True); status = models.CharField(max_length=20, default="todo")
    created_at = models.DateTimeField(auto_now_add=True); updated_at = models.DateTimeField(auto_now=True)

class ScheduleBlock(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="blocks"); task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name="blocks")
    start_at = models.DateTimeField(); end_at = models.DateTimeField(); kind = models.CharField(max_length=10, default="focus")
    technique = models.CharField(max_length=20, default="flowtime"); status = models.CharField(max_length=15, default="planned")
    reasons = models.JSONField(default=list); locked = models.BooleanField(default=False); source = models.CharField(max_length=10, default="engine")
    created_at = models.DateTimeField(auto_now_add=True); updated_at = models.DateTimeField(auto_now=True)
    class Meta: ordering = ["start_at"]

class PlanProposal(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="proposals"); kind = models.CharField(max_length=20)
    summary = models.CharField(max_length=500); payload = models.JSONField(default=dict); preview = models.JSONField(default=dict); fingerprint = models.CharField(max_length=64, blank=True, default="")
    status = models.CharField(max_length=12, default="pending"); expires_at = models.DateTimeField(); created_at = models.DateTimeField(auto_now_add=True)

class CheckIn(models.Model):
    OUTCOMES = [("done", "done"), ("partial", "partial"), ("skipped", "skipped")]
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="checkins")
    block = models.OneToOneField(ScheduleBlock, on_delete=models.CASCADE, related_name="checkin")
    outcome = models.CharField(max_length=10, choices=OUTCOMES)
    blocker = models.CharField(max_length=30, blank=True)
    note = models.CharField(max_length=500, blank=True)
    energy = models.PositiveSmallIntegerField(null=True, blank=True)
    temporary_pattern = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

class ProfileInsight(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="insights")
    field = models.CharField(max_length=40)
    old_value = models.CharField(max_length=40)
    new_value = models.CharField(max_length=40)
    rule_code = models.CharField(max_length=30)
    reason = models.CharField(max_length=300)
    evidence = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)
    undone_at = models.DateTimeField(null=True, blank=True)
    class Meta:
        ordering = ["-created_at"]

class CoachMessage(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="coach_messages")
    role = models.CharField(max_length=10, choices=[("user", "user"), ("coach", "coach")])
    text = models.CharField(max_length=2000)
    created_at = models.DateTimeField(auto_now_add=True)

class PlanMessage(models.Model):
    goal = models.ForeignKey(Goal, on_delete=models.CASCADE, related_name="messages")
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="plan_messages")
    role = models.CharField(max_length=10, choices=[("user", "user"), ("assistant", "assistant")])
    text = models.CharField(max_length=3000)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ["created_at", "id"]

class Feedback(models.Model):
    CATEGORIES = [("idea", "Idea"), ("issue", "Something is broken"), ("experience", "My experience"), ("other", "Other")]
    STATUS = [("new", "New"), ("reviewing", "Reviewing"), ("done", "Done")]
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="feedback")
    category = models.CharField(max_length=16, choices=CATEGORIES, default="experience")
    message = models.TextField(max_length=3000)
    status = models.CharField(max_length=12, choices=STATUS, default="new")
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ["-created_at"]
        verbose_name_plural = "feedback"
    def __str__(self): return f"{self.get_category_display()} · {self.user.email} · {self.created_at:%Y-%m-%d}"

