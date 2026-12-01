from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db.models import Sum
from django.http import Http404
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Profile

from .models import Post

User = get_user_model()

# (id, label, stat, target)
BADGES = [
    ("first_post", "First post", "posts", 1),
    ("ten_posts", "10 posts", "posts", 10),
    ("hundred_posts", "100 posts", "posts", 100),
    ("streak_3", "3-day streak", "streak", 3),
    ("streak_7", "7-day streak", "streak", 7),
    ("streak_30", "30-day streak", "streak", 30),
    ("followers_10", "10 followers", "followers", 10),
    ("followers_100", "100 followers", "followers", 100),
    ("likes_100", "100 likes received", "likes", 100),
]


def streaks(days):
    """days is a set of dates (UTC) with at least one post. Returns (current, longest)."""
    if not days:
        return 0, 0
    longest = run = 0
    previous = None
    for day in sorted(days):
        run = run + 1 if previous and (day - previous).days == 1 else 1
        longest = max(longest, run)
        previous = day
    today = timezone.now().date()
    day = today if today in days else today - timedelta(days=1)
    current = 0
    while day in days:
        current += 1
        day -= timedelta(days=1)
    return current, longest


class ProgressView(APIView):
    """Streaks, badges, and the next milestone for any profile. Days count in UTC."""

    def get(self, request, username):
        user = User.objects.filter(username__iexact=username).first()
        if user is None:
            raise Http404
        profile, _ = Profile.objects.get_or_create(user=user)
        created = Post.objects.filter(author=user, parent=None).order_by("-created_at").values_list("created_at", flat=True)[:400]
        days = {c.date() for c in created}
        current, longest = streaks(days)
        today = timezone.now().date()
        week = [(today - timedelta(days=6 - i)) in days for i in range(7)]  # oldest first, ends today
        stats = {
            "posts": Post.objects.filter(author=user, parent=None).count(),
            "streak": longest,
            "followers": profile.followers_count,
            "likes": Post.objects.filter(author=user).aggregate(total=Sum("like_count"))["total"] or 0,
        }
        badges = [
            {"id": bid, "label": label, "earned": stats[stat] >= target, "progress": min(stats[stat], target), "target": target}
            for bid, label, stat, target in BADGES
        ]
        upcoming = next((b for b in badges if not b["earned"]), None)
        return Response(
            {
                "streak": {"current": current, "longest": longest},
                "week": week,
                "week_start": (today - timedelta(days=6)).isoformat(),
                "stats": stats,
                "badges": badges,
                "next_milestone": upcoming,
            }
        )
