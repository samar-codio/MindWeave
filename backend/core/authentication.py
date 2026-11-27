from django.contrib.auth import get_user_model
from django.core import signing
from rest_framework.authentication import BaseAuthentication


class BearerAuthentication(BaseAuthentication):
    """Authenticate Firebase-browser API requests without relying on rewrite cookies."""

    def authenticate(self, request):
        authorization = request.headers.get("Authorization", "")
        if not authorization.startswith("Bearer "):
            return None
        token = authorization[7:].strip()
        if not token:
            return None
        try:
            payload = signing.loads(token, salt="mindweave.bearer", max_age=14 * 24 * 60 * 60)
            user = get_user_model().objects.get(pk=payload["uid"], is_active=True)
        except (signing.BadSignature, KeyError, TypeError, ValueError, get_user_model().DoesNotExist):
            return None
        return (user, token)


def issue_bearer_token(user):
    return signing.dumps({"uid": str(user.pk)}, salt="mindweave.bearer")
