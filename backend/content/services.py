from datetime import timedelta

from django.utils import timezone

from posts.services import create_post

from .models import ScheduledPost

STEP = {ScheduledPost.DAILY: timedelta(days=1), ScheduledPost.WEEKLY: timedelta(days=7)}


def publish_due():
    """Publish every scheduled post whose time has come. Safe to call often.
    A repeating series jumps to its next future slot, so a long gap never causes a flood."""
    now = timezone.now()
    published = 0
    for item in ScheduledPost.objects.filter(active=True, publish_at__lte=now):
        create_post(item.author, item.text)
        item.times_published += 1
        step = STEP.get(item.repeat)
        if step is None:
            item.active = False
        else:
            while item.publish_at <= now:
                item.publish_at += step
        item.save()
        published += 1
    return published
