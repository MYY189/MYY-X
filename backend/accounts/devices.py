import hashlib

from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone

from notifications.utils import notify_self

from .models import Device

BROWSERS = [("Edg/", "Edge"), ("OPR/", "Opera"), ("Firefox/", "Firefox"), ("Chrome/", "Chrome"), ("Safari/", "Safari")]
SYSTEMS = [("Windows", "Windows"), ("iPhone", "iPhone"), ("iPad", "iPad"), ("Android", "Android"), ("Mac OS X", "Mac"), ("Linux", "Linux")]


def describe(user_agent):
    browser = next((name for key, name in BROWSERS if key in user_agent), "Browser")
    system = next((name for key, name in SYSTEMS if key in user_agent), "unknown device")
    return f"{browser} on {system}"


def device_hash(request):
    ua = request.META.get("HTTP_USER_AGENT", "")[:300]
    return hashlib.sha256((settings.SECRET_KEY + ua).encode()).hexdigest()


def record_device(request, user):
    """Remember this device. If it is new and the account has signed in before,
    send an email and an in-app alert."""
    ua = request.META.get("HTTP_USER_AGENT", "")[:300]
    ip = request.META.get("REMOTE_ADDR", "")
    device, created = Device.objects.get_or_create(
        user=user, device_hash=device_hash(request), defaults={"label": describe(ua), "ip": ip}
    )
    if not created:
        device.ip = ip
        device.last_seen = timezone.now()
        device.save()
        return
    if not Device.objects.filter(user=user).exclude(pk=device.pk).exists():
        return  # first ever sign-in: nothing to compare against

    notify_self(user, "login", f"New sign-in from {device.label}")
    frontend = getattr(settings, "FRONTEND_URL", "http://localhost:5173")
    try:
        send_mail(
            subject="New sign-in to your MYY account",
            message=(
                f"We noticed a new sign-in from {device.label} (IP {ip or 'unknown'}).\n\n"
                "If this was you, no action is needed.\n"
                f"If it wasn't, reset your password right away: {frontend}/forgot"
            ),
            from_email=None,
            recipient_list=[user.email],
        )
    except Exception:
        pass  # an email problem must never block signing in
