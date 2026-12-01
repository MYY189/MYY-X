from django.conf import settings
from django.db import models


class Notification(models.Model):
    LIKE, FOLLOW, REPLY, MENTION = "like", "follow", "reply", "mention"

    user = models.ForeignKey(  # who receives it
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications"
    )
    actor = models.ForeignKey(  # who caused it
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="caused_notifications"
    )
    actor_username = models.CharField(max_length=150)
    type = models.CharField(max_length=10)
    post = models.ForeignKey("posts.Post", null=True, blank=True, on_delete=models.CASCADE)
    snippet = models.CharField(max_length=80, blank=True)
    read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        indexes = [models.Index(fields=["user", "-created_at"])]
