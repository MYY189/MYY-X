from django.conf import settings
from django.db import models
from django.utils import timezone


class Profile(models.Model):
    """Extra data for Django's built-in User. Counters avoid counting rows on every request."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile"
    )
    bio = models.CharField(max_length=160, blank=True)
    avatar_url = models.URLField(blank=True)
    # Profile banner: empty (default), "preset:<name>", or an image uploaded here
    banner_url = models.CharField(max_length=300, blank=True)
    followers_count = models.PositiveIntegerField(default=0)
    following_count = models.PositiveIntegerField(default=0)
    ai_enabled = models.BooleanField(default=False)  # personal AI is opt-in
    email_verified = models.BooleanField(default=False)
    # Privacy controls
    discoverable = models.BooleanField(default=True)   # appear in search
    is_private = models.BooleanField(default=False)    # people must be approved to follow you
    share_location = models.BooleanField(default=False)  # join the local feed
    location = models.CharField(max_length=60, blank=True)  # city, set by the user
    # Authenticator app (TOTP)
    totp_secret = models.CharField(max_length=64, blank=True)
    totp_enabled = models.BooleanField(default=False)
    # Google sign-in: the stable Google account id ("sub") once linked
    google_sub = models.CharField(max_length=64, blank=True, db_index=True)
    # Sign-in tokens issued before this moment are rejected (sign out everywhere, password reset)
    tokens_valid_after = models.DateTimeField(null=True, blank=True)


class Follow(models.Model):
    follower = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="following_set"
    )
    following = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="follower_set"
    )
    status = models.CharField(max_length=10, default="accepted")  # "pending" for private accounts
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["follower", "following"], name="unique_follow")
        ]


class AuthChallenge(models.Model):
    """One pending sign-in or sign-up. Tokens are issued only after the email code
    (otp_verified) and then the CAPTCHA are both passed."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="auth_challenges"
    )
    key = models.CharField(max_length=64, unique=True)
    purpose = models.CharField(max_length=10)  # "login" or "register"
    code_hash = models.CharField(max_length=64)
    method = models.CharField(max_length=10, default="email")  # "email" or "totp"
    attempts = models.PositiveSmallIntegerField(default=0)
    otp_verified = models.BooleanField(default=False)
    expires_at = models.DateTimeField()
    last_sent_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)


class Device(models.Model):
    """A browser or phone that has signed in. Used for new-device alerts."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="devices"
    )
    device_hash = models.CharField(max_length=64)
    label = models.CharField(max_length=80)
    ip = models.CharField(max_length=45, blank=True)
    first_seen = models.DateTimeField(auto_now_add=True)
    last_seen = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "device_hash"], name="unique_device")
        ]
