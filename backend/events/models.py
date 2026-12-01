from django.conf import settings
from django.db import models


class Event(models.Model):
    host = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="events")
    host_username = models.CharField(max_length=150)
    title = models.CharField(max_length=80)
    description = models.CharField(max_length=500, blank=True)
    location = models.CharField(max_length=80, blank=True)
    starts_at = models.DateTimeField(db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)


class RSVP(models.Model):
    GOING, INTERESTED = "going", "interested"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="rsvps")
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="rsvps")
    status = models.CharField(max_length=12)
    reminded = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "event"], name="unique_rsvp")]
