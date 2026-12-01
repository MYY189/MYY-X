import re
import secrets

from django.conf import settings
from django.contrib.auth import get_user_model

from .models import Profile
from .names import clean_name

User = get_user_model()


class GoogleAuthError(Exception):
    """code is one of: not_configured, invalid, unverified"""

    def __init__(self, code):
        super().__init__(code)
        self.code = code


def verify_credential(credential):
    """Checks a Google ID token (signature, audience, expiry) and returns its claims."""
    client_id = getattr(settings, "GOOGLE_CLIENT_ID", "")
    if not client_id:
        raise GoogleAuthError("not_configured")
    try:
        from google.auth.transport import requests as google_requests
        from google.oauth2 import id_token

        info = id_token.verify_oauth2_token(credential, google_requests.Request(), client_id)
    except Exception as exc:
        raise GoogleAuthError("invalid") from exc
    if not (info.get("sub") and info.get("email") and info.get("email_verified")):
        raise GoogleAuthError("unverified")
    return info


def unique_username(email):
    base = re.sub(r"[^A-Za-z0-9_]", "", email.split("@")[0])[:15]
    if len(base) < 3:
        base = (base + "user")[:15]
    candidate = base
    while User.objects.filter(username__iexact=candidate).exists():
        candidate = f"{base}{secrets.randbelow(9000) + 1000}"
    return candidate


def google_names(info):
    first = clean_name(info.get("given_name"))
    last = clean_name(info.get("family_name"))
    if not first and info.get("name"):
        parts = str(info["name"]).split()
        first = clean_name(parts[0]) if parts else None
        last = last or (clean_name(" ".join(parts[1:])) if len(parts) > 1 else None)
    return first or "", last or ""


def user_from_google(info):
    """Finds or creates the account for a verified Google identity."""
    email = info["email"].lower()
    sub = info["sub"]

    linked = Profile.objects.filter(google_sub=sub).first()
    if linked:
        return linked.user

    user = User.objects.filter(email__iexact=email).first()
    if user:
        profile, _ = Profile.objects.get_or_create(user=user)
        if not profile.email_verified:
            # Someone may have signed up with this email before its owner proved it.
            # Remove their password so only the real owner (via Google) can get in.
            user.set_unusable_password()
            user.save()
        profile.google_sub = sub
        profile.email_verified = True
        profile.save()
        if not user.first_name and not user.last_name:
            user.first_name, user.last_name = google_names(info)
            user.save()
        return user

    first, last = google_names(info)
    user = User.objects.create_user(
        username=unique_username(email), email=email, first_name=first, last_name=last
    )  # no password
    picture = str(info.get("picture", ""))
    Profile.objects.create(
        user=user, email_verified=True, google_sub=sub,
        avatar_url=picture if picture.startswith("https://") and len(picture) <= 200 else "",
    )
    return user
