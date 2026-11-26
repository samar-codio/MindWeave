from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import health, csrf, register, login_view, logout_view, me, profile, GoalViewSet, TaskViewSet, BlockViewSet, propose_schedule, proposal_accept, proposal_reject, dashboard, check_in, lens_compare, coach_messages
router = DefaultRouter(); router.register("goals", GoalViewSet, basename="goal"); router.register("tasks", TaskViewSet, basename="task"); router.register("blocks", BlockViewSet, basename="block")
urlpatterns = [path("health/", health), path("auth/csrf/", csrf), path("auth/register/", register), path("auth/login/", login_view), path("auth/logout/", logout_view), path("auth/me/", me), path("profile/", profile), path("schedule/propose/", propose_schedule), path("proposals/<int:pk>/accept/", proposal_accept), path("proposals/<int:pk>/reject/", proposal_reject), path("blocks/<int:pk>/check-in/", check_in), path("lens/compare/", lens_compare), path("coach/messages/", coach_messages), path("dashboard/", dashboard), path("", include(router.urls))]

