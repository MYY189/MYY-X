import re
import secrets

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.db import IntegrityError
from django.db.models import F
from django.http import Http404
from django.utils import timezone
from rest_framework import permissions
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from notifications.models import Notification
from notifications.utils import notify
from posts.uploads import valid_media_urls
from safety.utils import blocked_ids, is_blocked_between

from . import devices, otp
from .googleauth import GoogleAuthError, user_from_google, verify_credential
from .authentication import is_revoked
from .captcha import verify_turnstile
from .models import AuthChallenge, Follow, Profile
from .names import clean_name
from .serializers import user_dict

User = get_user_model()
USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,20}$")
BANNER_PRESETS = {"aurora", "sunset", "ocean", "forest", "midnight", "rose"}
EXPIRED = "That sign-in session expired. Please start again."


def tokens_for(user):
    refresh = RefreshToken.for_user(user)
    return {"access": str(refresh.access_token), "refresh": str(refresh)}


def get_user_or_404(username):
    try:
        return User.objects.get(username__iexact=username)
    except User.DoesNotExist:
        raise Http404


def challenge_payload(challenge):
    return {
        "challenge": challenge.key,
        "email_hint": otp.mask_email(challenge.user.email),
        "stage": "captcha" if challenge.otp_verified else "otp",
        "method": challenge.method,
    }


def load_challenge(request):
    """Returns (challenge, None) or (None, error Response)."""
    key = str(request.data.get("challenge", ""))
    # Password-reset challenges are deliberately excluded: they can never lead to tokens.
    challenge = (
        AuthChallenge.objects.filter(key=key, purpose__in=["login", "register", "google"]).first()
        if key
        else None
    )
    if challenge is None:
        return None, Response({"detail": EXPIRED}, status=400)
    if challenge.expires_at < timezone.now():
        challenge.delete()
        return None, Response({"detail": EXPIRED}, status=400)
    return challenge, None


class AuthStepView(APIView):
    """Base for the public sign-in steps: no login needed, but rate limited."""

    authentication_classes = []
    permission_classes = [permissions.AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"


class RegisterView(AuthStepView):
    def post(self, request):
        username = str(request.data.get("username", "")).strip()
        email = str(request.data.get("email", "")).strip().lower()
        password = str(request.data.get("password", ""))
        first_name = clean_name(request.data.get("first_name"))
        last_name = clean_name(request.data.get("last_name"))
        errors = {}

        if first_name is None:
            errors["first_name"] = "Enter your first name (letters only, up to 30 characters)."
        if last_name is None:
            errors["last_name"] = "Enter your last name (letters only, up to 30 characters)."
        if not USERNAME_RE.match(username):
            errors["username"] = "Use 3-20 letters, numbers, or underscores."
        elif User.objects.filter(username__iexact=username).exists():
            errors["username"] = "That username is taken."

        if "@" not in email or "." not in email.split("@")[-1]:
            errors["email"] = "Enter a valid email address."
        elif User.objects.filter(email__iexact=email).exists():
            errors["email"] = "An account with that email already exists."

        try:
            validate_password(password)
        except ValidationError as exc:
            errors["password"] = " ".join(exc.messages)

        if errors:
            return Response({"errors": errors}, status=400)

        user = User.objects.create_user(
            username=username, email=email, password=password, first_name=first_name, last_name=last_name
        )
        Profile.objects.create(user=user)
        # No tokens yet: the email code and CAPTCHA come first.
        return Response(challenge_payload(otp.start_challenge(user, "register")), status=201)


class LoginView(AuthStepView):
    def post(self, request):
        username = str(request.data.get("username", "")).strip()
        password = str(request.data.get("password", ""))
        user = User.objects.filter(username__iexact=username).first() if username else None

        if user is None:
            make_password(password)  # keep timing similar whether or not the account exists
        if user is None or not user.is_active or not user.check_password(password):
            return Response({"detail": "Username or password is incorrect."}, status=401)
        if not user.email:
            return Response({"detail": "This account has no email address for a code."}, status=400)

        return Response(challenge_payload(otp.start_challenge(user, "login")))


class GoogleLoginView(AuthStepView):
    """Sign in or sign up with Google. The ID token is verified on the server. After that the
    normal last steps still apply (authenticator code if enabled, then the CAPTCHA)."""

    def post(self, request):
        try:
            info = verify_credential(str(request.data.get("credential", "")))
        except GoogleAuthError as exc:
            messages = {
                "not_configured": "Google sign-in isn't set up on this server yet.",
                "unverified": "Your Google email isn't verified, so we can't use it.",
                "invalid": "Google sign-in failed. Please try again.",
            }
            return Response({"detail": messages[exc.code]}, status=503 if exc.code == "not_configured" else 400)
        user = user_from_google(info)
        if not user.is_active:
            return Response({"detail": "This account is disabled."}, status=403)
        return Response(challenge_payload(otp.start_google_challenge(user)))


class OtpVerifyView(AuthStepView):
    throttle_scope = "otp"

    def post(self, request):
        challenge, error = load_challenge(request)
        if error:
            return error
        if challenge.otp_verified:
            return Response(challenge_payload(challenge))

        code = re.sub(r"\D", "", str(request.data.get("code", "")))
        if len(code) != 6:
            return Response({"detail": "Enter the 6-digit code."}, status=400)

        result = otp.check_code(challenge, code)
        if result == "locked":
            challenge.delete()
            return Response(
                {"detail": "Too many wrong codes. Sign in again to get a new one."}, status=429
            )
        if result == "wrong":
            left = otp.MAX_ATTEMPTS - challenge.attempts
            return Response(
                {"detail": f"That code is incorrect. {left} attempt{'s' if left != 1 else ''} left."},
                status=400,
            )

        challenge.otp_verified = True
        challenge.expires_at = timezone.now() + otp.CAPTCHA_WINDOW
        challenge.save()
        Profile.objects.filter(user=challenge.user).update(email_verified=True)
        return Response(challenge_payload(challenge))


class OtpResendView(AuthStepView):
    throttle_scope = "otp"

    def post(self, request):
        challenge, error = load_challenge(request)
        if error:
            return error
        if challenge.otp_verified:
            return Response(challenge_payload(challenge))
        if challenge.method == "totp":
            return Response({"detail": "Authenticator codes can't be re-sent. Open your app."}, status=400)
        wait = otp.seconds_until_resend(challenge)
        if wait:
            return Response({"detail": f"Wait {wait}s before asking for another code."}, status=429)
        otp.resend_code(challenge)
        return Response({"sent": True, "retry_in": int(otp.RESEND_AFTER.total_seconds())})


class CaptchaView(AuthStepView):
    """Final step. Only succeeds after the email code, and then issues the tokens."""

    def post(self, request):
        challenge, error = load_challenge(request)
        if error:
            return error
        if not challenge.otp_verified:
            return Response({"detail": "Enter your email code first."}, status=400)
        if not verify_turnstile(request.data.get("token"), request.META.get("REMOTE_ADDR")):
            return Response({"detail": "Captcha check failed. Please try again."}, status=400)

        user = challenge.user
        challenge.delete()
        devices.record_device(request, user)
        return Response({"user": user_dict(user, user), **tokens_for(user)})


class PasswordForgotView(AuthStepView):
    """Always answers the same way, so it can't be used to find out who has an account."""

    def post(self, request):
        email = str(request.data.get("email", "")).strip().lower()
        user = User.objects.filter(email__iexact=email).first() if "@" in email else None
        key = otp.start_challenge(user, "reset").key if user else secrets.token_urlsafe(24)
        hint = otp.mask_email(email) if "@" in email else ""
        return Response({"challenge": key, "email_hint": hint, "stage": "otp"})


class PasswordResetView(AuthStepView):
    throttle_scope = "otp"

    def post(self, request):
        generic = Response({"detail": "That code is incorrect or has expired."}, status=400)
        key = str(request.data.get("challenge", ""))
        code = re.sub(r"\D", "", str(request.data.get("code", "")))
        password = str(request.data.get("password", ""))

        challenge = AuthChallenge.objects.filter(key=key, purpose="reset").first() if key else None
        if challenge is None or len(code) != 6:
            return generic
        if challenge.expires_at < timezone.now():
            challenge.delete()
            return generic

        result = otp.check_code(challenge, code)
        if result == "locked":
            challenge.delete()
        if result != "ok":
            return generic

        try:
            validate_password(password, challenge.user)
        except ValidationError as exc:
            return Response({"errors": {"password": " ".join(exc.messages)}}, status=400)

        user = challenge.user
        user.set_password(password)
        user.save()
        Profile.objects.filter(user=user).update(tokens_valid_after=timezone.now())
        challenge.delete()
        return Response({"ok": True})


class RefreshView(AuthStepView):
    """Exchanges a refresh token for a new access token, unless the session was revoked."""

    throttle_scope = "otp"

    def post(self, request):
        invalid = Response({"detail": "Your session expired. Please sign in again."}, status=401)
        try:
            token = RefreshToken(str(request.data.get("refresh", "")))
            user = User.objects.filter(pk=token["user_id"]).first()
        except (TokenError, KeyError, ValueError, ValidationError):
            return invalid
        if user is None or not user.is_active or is_revoked(user, token):
            return invalid
        return Response({"access": str(token.access_token)})


class LogoutAllView(APIView):
    """Sign out everywhere: every token issued so far stops working."""

    def post(self, request):
        Profile.objects.filter(user=request.user).update(tokens_valid_after=timezone.now())
        return Response(status=204)


class MeView(APIView):
    def get(self, request):
        return Response(user_dict(request.user, request.user))


class UserSuggestView(APIView):
    """Username suggestions while typing @mentions."""

    def get(self, request):
        q = request.query_params.get("q", "").strip().lstrip("@")[:20]
        if not q:
            return Response([])
        hidden = list(blocked_ids(request.user)) + list(
            Profile.objects.filter(discoverable=False).values_list("user_id", flat=True)
        )
        users = User.objects.filter(username__istartswith=q, is_active=True).exclude(pk__in=hidden)[:6]
        avatars = dict(Profile.objects.filter(user_id__in=[u.pk for u in users]).values_list("user_id", "avatar_url"))
        return Response(
            [
                {
                    "username": u.username,
                    "display_name": f"{u.first_name} {u.last_name}".strip() or u.username,
                    "avatar_url": avatars.get(u.pk, ""),
                }
                for u in users
            ]
        )


class UserDetailView(APIView):
    def get(self, request, username):
        return Response(user_dict(get_user_or_404(username), request.user))

    def patch(self, request, username):
        user = get_user_or_404(username)
        if user.pk != request.user.pk:
            return Response({"detail": "You can only edit your own profile."}, status=403)

        profile, _ = Profile.objects.get_or_create(user=user)
        errors = {}
        new_names = {}
        for field in ("first_name", "last_name"):
            if field in request.data:
                cleaned = clean_name(request.data[field])
                if cleaned is None:
                    errors[field] = "Use letters only, up to 30 characters."
                else:
                    new_names[field] = cleaned
        if "bio" in request.data:
            bio = str(request.data["bio"]).strip()
            if len(bio) > 160:
                errors["bio"] = "Keep your bio under 160 characters."
            else:
                profile.bio = bio
        if "banner_url" in request.data:
            banner = str(request.data["banner_url"]).strip()
            if banner.startswith("preset:"):
                if banner[7:] in BANNER_PRESETS:
                    profile.banner_url = banner
                else:
                    errors["banner_url"] = "Choose one of the colour presets."
            elif not banner:
                profile.banner_url = ""  # back to the default
            elif (
                banner.startswith(settings.MEDIA_URL)
                and valid_media_urls([banner])
                and banner.rsplit(".", 1)[-1].lower() in ("jpg", "png", "gif", "webp")
            ):
                profile.banner_url = banner
            else:
                errors["banner_url"] = "Upload a JPG, PNG, GIF, or WebP image for your banner."
        if "avatar_url" in request.data:
            url = str(request.data["avatar_url"]).strip()
            is_ours = url.startswith(settings.MEDIA_URL) and valid_media_urls([url])
            if is_ours and url.rsplit(".", 1)[-1].lower() not in ("jpg", "png", "gif", "webp"):
                errors["avatar_url"] = "Choose a JPG, PNG, GIF, or WebP image."
            elif is_ours or not url:
                profile.avatar_url = url  # empty removes the photo
            else:
                try:
                    URLValidator(schemes=["https"])(url)
                    profile.avatar_url = url
                except ValidationError:
                    errors["avatar_url"] = "Upload a photo, or use a full https:// image link."
        if errors:
            return Response({"errors": errors}, status=400)

        profile.save()
        return Response(user_dict(user, request.user))


def change_counts(follower, following, delta):
    Profile.objects.filter(user=following).update(followers_count=F("followers_count") + delta)
    Profile.objects.filter(user=follower).update(following_count=F("following_count") + delta)


class FollowView(APIView):
    """Toggle: follow, request to follow (private accounts), or undo either."""

    def post(self, request, username):
        target = get_user_or_404(username)
        if target.pk == request.user.pk:
            return Response({"detail": "You can't follow yourself."}, status=400)
        if is_blocked_between(request.user, target):
            return Response({"detail": "You can't follow this account."}, status=403)

        existing = Follow.objects.filter(follower=request.user, following=target).first()
        if existing:
            if existing.status == "accepted":
                change_counts(request.user, target, -1)
            existing.delete()
            return Response(user_dict(target, request.user))

        private = Profile.objects.get_or_create(user=target)[0].is_private
        try:
            Follow.objects.create(
                follower=request.user, following=target, status="pending" if private else "accepted"
            )
        except IntegrityError:
            return Response(user_dict(target, request.user))  # a double click
        if private:
            notify(target, request.user, "follow_request")
        else:
            change_counts(request.user, target, 1)
            notify(target, request.user, Notification.FOLLOW)
        return Response(user_dict(target, request.user))


class FollowRequestListView(APIView):
    def get(self, request):
        pending = Follow.objects.filter(following=request.user, status="pending").order_by("-created_at")[:50]
        return Response(
            [
                {"username": User.objects.get(pk=f.follower_id).username, "created_at": f.created_at.isoformat()}
                for f in pending
            ]
        )


class FollowRequestActionView(APIView):
    """action is "accept" or "decline"."""

    def post(self, request, username, action):
        if action not in ("accept", "decline"):
            raise Http404
        follower = get_user_or_404(username)
        link = Follow.objects.filter(follower=follower, following=request.user, status="pending").first()
        if link is None:
            raise Http404
        if action == "accept":
            link.status = "accepted"
            link.save()
            change_counts(follower, request.user, 1)
            notify(follower, request.user, "accepted")
        else:
            link.delete()
        return Response({"ok": True})
