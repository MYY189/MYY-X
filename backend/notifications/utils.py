from .models import Notification
from .realtime import push


def notify(recipient, actor, kind, post=None):
    """Create a notification. Never notifies you about your own actions, and never
    repeats a like or follow (so liking and unliking can't spam someone)."""
    if recipient.pk == actor.pk:
        return
    if kind in (Notification.LIKE, Notification.FOLLOW):
        if Notification.objects.filter(
            user=recipient, actor=actor, type=kind, post=post
        ).exists():
            return
    Notification.objects.create(
        user=recipient,
        actor=actor,
        actor_username=actor.username,
        type=kind,
        post=post,
        snippet=(post.text[:80] if post else ""),
    )
    push(recipient.pk, {"type": "notification", "kind": kind, "from": actor.username})


def notify_self(user, kind, text):
    """A notice that is about you (milestones, new-device sign-ins)."""
    Notification.objects.create(user=user, actor=user, actor_username=user.username, type=kind, snippet=text[:80])
    push(user.pk, {"type": "notification", "kind": kind, "from": user.username})


def send_event_reminders(user):
    """Called whenever the unread badge refreshes. Creates a reminder for any event the
    user said they are going to that starts within the hour. No scheduler needed."""
    from datetime import timedelta

    from django.utils import timezone

    from events.models import RSVP

    now = timezone.now()
    for rsvp in RSVP.objects.filter(user=user, status="going", reminded=False):
        event = rsvp.event
        if now <= event.starts_at <= now + timedelta(hours=1):
            notify_self(user, "event", f"Starting soon: {event.title}")
            rsvp.reminded = True
            rsvp.save()
