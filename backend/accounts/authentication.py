from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.authentication import JWTAuthentication

from .models import Profile


def is_revoked(user, token):
    """True if this token was issued before the user signed out everywhere or reset their password."""
    profile = Profile.objects.filter(user=user).first()
    if profile is None or profile.tokens_valid_after is None:
        return False
    return int(token.get("iat", 0)) <= int(profile.tokens_valid_after.timestamp())


class MYYJWTAuthentication(JWTAuthentication):
    def get_user(self, validated_token):
        user = super().get_user(validated_token)
        if is_revoked(user, validated_token):
            raise AuthenticationFailed("You were signed out. Please sign in again.", code="token_revoked")
        return user
