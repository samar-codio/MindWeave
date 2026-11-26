from django.contrib import admin

from .models import Feedback


@admin.register(Feedback)
class FeedbackAdmin(admin.ModelAdmin):
    list_display = ("created_at", "category", "status", "user")
    list_filter = ("status", "category", "created_at")
    search_fields = ("message", "user__email", "user__first_name")
    readonly_fields = ("user", "category", "message", "created_at")
    ordering = ("-created_at",)
