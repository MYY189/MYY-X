from collections import Counter
from datetime import timedelta

from django.core.cache import cache
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Follow, Profile
from accounts.serializers import user_dict
from safety.utils import blocked_ids

from .models import Post
from .visibility import following_ids


class TrendingView(APIView):
    """Hashtags used most in public posts over the last 24 hours (cached for a minute)."""

    def get(self, request):
        def compute():
            since = timezone.now() - timedelta(hours=24)
            rows = Post.objects.filter(created_at__gte=since, visibility="public").values_list("hashtags", flat=True)[:3000]
            counts = Counter(tag for tags in rows for tag in (tags or []))
            return [{"tag": tag, "count": n} for tag, n in counts.most_common(10)]

        return Response(cache.get_or_set("trending:24h", compute, 60))


class SuggestionsView(APIView):
    """Accounts followed by the people you follow, then popular accounts to fill the list."""

    def get(self, request):
        me = request.user
        mine = following_ids(me)
        exclude = set(mine) | {me.pk} | blocked_ids(me)
        pending = set(Follow.objects.filter(follower=me, status="pending").values_list("following_id", flat=True))
        exclude |= pending

        counts = Counter()
        if mine:
            for uid in Follow.objects.filter(follower_id__in=mine, status="accepted").values_list("following_id", flat=True):
                if uid not in exclude:
                    counts[uid] += 1
        picked = [uid for uid, _ in counts.most_common(5)]

        if len(picked) < 5:
            hidden = set(Profile.objects.filter(discoverable=False).values_list("user_id", flat=True))
            popular = Profile.objects.order_by("-followers_count")[:30]
            for profile in popular:
                if len(picked) >= 5:
                    break
                if profile.user_id not in exclude and profile.user_id not in hidden and profile.user_id not in picked:
                    picked.append(profile.user_id)

        from django.contrib.auth import get_user_model

        User = get_user_model()
        users = {u.pk: u for u in User.objects.filter(pk__in=picked)}
        return Response([user_dict(users[uid], me) for uid in picked if uid in users])


class HashtagSuggestView(APIView):
    """Hashtag suggestions while typing: tags used in public posts over the last week."""

    def get(self, request):
        q = request.query_params.get("q", "").strip().lstrip("#").lower()[:30]

        def compute():
            since = timezone.now() - timedelta(days=7)
            rows = Post.objects.filter(created_at__gte=since, visibility="public").values_list("hashtags", flat=True)[:5000]
            return Counter(tag for tags in rows for tag in (tags or [])).most_common(500)

        counts = cache.get_or_set("hashtags:7d", compute, 300)
        tags = [t for t, _ in counts if t.startswith(q)] if q else [t for t, _ in counts[:6]]
        return Response([{"tag": t} for t in tags[:6]])
