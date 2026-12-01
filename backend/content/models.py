from django.conf import settings
from django.db import models


class Story(models.Model):
    """A photo or short note that disappears after 24 hours."""

    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="stories")
    author_username = models.CharField(max_length=150)
    text = models.CharField(max_length=200, blank=True)
    media_url = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(db_index=True)


class Article(models.Model):
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="articles")
    author_username = models.CharField(max_length=150)
    title = models.CharField(max_length=120)
    body = models.TextField()
    cover_url = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)


class ScheduledPost(models.Model):
    """A post that publishes later, once or on a repeat (a series like "Tip of the day")."""

    NONE, DAILY, WEEKLY = "none", "daily", "weekly"

    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="scheduled_posts")
    text = models.CharField(max_length=280)
    publish_at = models.DateTimeField(db_index=True)
    repeat = models.CharField(max_length=10, default="none")
    active = models.BooleanField(default=True)
    times_published = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
