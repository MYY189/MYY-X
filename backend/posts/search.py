from django.contrib.auth import get_user_model
from django.db.models import Q
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Profile
from accounts.serializers import user_dict
from safety.utils import blocked_ids, filter_posts

from .models import Post
from .serializers import PostContext, post_dict
from .visibility import visible_q

User = get_user_model()


class SearchView(APIView):
    """Simple search for the first version: people by username (only those who chose to
    be discoverable) and posts by text, so searching #react finds posts that contain it."""

    def get(self, request):
        q = request.query_params.get("q", "").strip()[:100]
        if len(q) < 2:
            return Response({"query": q, "users": [], "posts": []})

        hidden = list(Profile.objects.filter(discoverable=False).values_list("user_id", flat=True))
        hidden += list(blocked_ids(request.user))
        users = User.objects.filter(
            Q(username__icontains=q) | Q(first_name__icontains=q) | Q(last_name__icontains=q), is_active=True
        ).exclude(pk__in=hidden)[:8]
        matches = Post.objects.filter(text__icontains=q, parent=None).filter(visible_q(request.user))
        posts = list(filter_posts(matches, request.user).exclude(author_id__in=hidden).order_by("-created_at")[:20])
        ctx = PostContext(posts, request.user)
        return Response(
            {
                "query": q,
                "users": [user_dict(u, request.user) for u in users],
                "posts": [post_dict(p, ctx) for p in posts],
            }
        )
