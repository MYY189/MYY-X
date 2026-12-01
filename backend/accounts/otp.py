import hashlib
import hmac
import secrets
from datetime import timedelta

from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone

from . import totp
from .models import AuthChallenge, Profile

OTP_TTL = timedelta(minutes=10)       # how long the emailed code is valid
CAPTCHA_WINDOW = timedelta(minutes=10)  # time allowed to finish the CAPTCHA after the code
RESEND_AFTER = timedelta(seconds=30)
MAX_ATTEMPTS = 5


def _hash(key, code):
    # Codes are stored as a keyed hash, never in plain text.
    return hmac.new(settings.SECRET_KEY.encode(), f"{key}:{code}".encode(), hashlib.sha256).hexdigest()


def _send(user, code):
    send_mail(
        subject="Your MYY verification code",
        message=(
            f"Your MYY code is {code}.\n\n"
            "It expires in 10 minutes. If you didn't try to sign in or sign up, "
            "you can ignore this email."
        ),
        from_email=None,
        recipient_list=[user.email],
    )


def mask_email(email):
    name, _, domain = email.partition("@")
    return f"{name[:1]}{'*' * max(len(name) - 1, 2)}@{domain}"


def _new_code():
    return f"{secrets.randbelow(10**6):06d}"


def start_challenge(user, purpose):
    AuthChallenge.objects.filter(user=user).delete()  # one live challenge per account
    key = secrets.token_urlsafe(24)
    now = timezone.now()

    profile = Profile.objects.filter(user=user).first()
    if purpose == "login" and profile is not None and profile.totp_enabled:
        # Authenticator app instead of email: nothing to send.
        return AuthChallenge.objects.create(
            user=user, key=key, purpose=purpose, method="totp", code_hash="",
            expires_at=now + OTP_TTL, last_sent_at=now,
        )

    code = _new_code()
    challenge = AuthChallenge.objects.create(
        user=user,
        key=key,
        purpose=purpose,
        code_hash=_hash(key, code),
        expires_at=now + OTP_TTL,
        last_sent_at=now,
    )
    _send(user, code)
    return challenge


def seconds_until_resend(challenge):
    wait = (challenge.last_sent_at + RESEND_AFTER - timezone.now()).total_seconds()
    return max(0, int(wait) + (1 if wait > 0 else 0))


def resend_code(challenge):
    code = _new_code()
    now = timezone.now()
    challenge.code_hash = _hash(challenge.key, code)
    challenge.attempts = 0
    challenge.expires_at = now + OTP_TTL
    challenge.last_sent_at = now
    challenge.save()
    _send(challenge.user, code)


def check_code(challenge, code):
    """Returns 'ok', 'wrong', or 'locked'. Counts every wrong guess."""
    if challenge.attempts >= MAX_ATTEMPTS:
        return "locked"
    if challenge.method == "totp":
        profile = Profile.objects.filter(user=challenge.user).first()
        ok = bool(profile and profile.totp_secret and totp.verify(profile.totp_secret, code))
    else:
        ok = hmac.compare_digest(challenge.code_hash, _hash(challenge.key, code))
    if ok:
        return "ok"
    challenge.attempts += 1
    challenge.save()
    return "locked" if challenge.attempts >= MAX_ATTEMPTS else "wrong"


def start_google_challenge(user):
    """Google already proved the email, so the emailed code is skipped. The authenticator
    app is still required if the account has it on, and the CAPTCHA always follows."""
    AuthChallenge.objects.filter(user=user).delete()
    key = secrets.token_urlsafe(24)
    now = timezone.now()
    profile = Profile.objects.filter(user=user).first()
    if profile is not None and profile.totp_enabled:
        return AuthChallenge.objects.create(
            user=user, key=key, purpose="google", method="totp", code_hash="",
            expires_at=now + OTP_TTL, last_sent_at=now,
        )
    return AuthChallenge.objects.create(
        user=user, key=key, purpose="google", method="email", code_hash="", otp_verified=True,
        expires_at=now + CAPTCHA_WINDOW, last_sent_at=now,
    )
