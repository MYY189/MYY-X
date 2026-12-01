from datetime import datetime, timedelta

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db.models import F
from django.http import Http404
from django.utils import timezone
from rest_framework.pagination import CursorPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Profile
from notifications.models import Notification
from notifications.utils import notify
from safety.utils import filter_posts, is_blocked_between

from .models import Like, PollVote, Post
from .serializers import PostContext, extract_hashtags, extract_mentions, post_dict, single, tag_index
from .services import clean_poll, create_post
from .uploads import valid_media_urls
from .visibility import can_see, following_ids, visible_q

User = get_user_model()
MAX_LEN = 280
EDIT_WINDOW = timedelta(minutes=30)


class PostPagination(CursorPagination):
    page_size = 20
    ordering = "-created_at"


def get_post_or_404(pk, user=None):
    """Finds a post. If a user is given, a post they may not see is treated as missing."""
    try:
        post = Post.objects.get(pk=pk)
    except (Post.DoesNotExist, ValidationError, ValueError):
        raise Http404
    if user is not None and (not can_see(post, user) or is_blocked_between(user, post.author)):
        raise Http404
    return post


class PostListMixin:
    def paginate_posts(self, request, queryset, mutes=True):
        """Every list of posts goes through here, so visibility, blocks, mutes, and
        muted words are applied the same way everywhere."""
        queryset = filter_posts(queryset.filter(visible_q(request.user)), request.user, mutes=mutes)
        paginator = PostPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        ctx = PostContext(page, request.user)
        return paginator.get_paginated_response([post_dict(p, ctx) for p in page])


class FeedView(PostListMixin, APIView):
    """Posts from people you follow, plus your own. Newest first, cursor-paginated."""

    def get(self, request):
        try:  # publish any scheduled posts that are due
            from content.services import publish_due

            publish_due()
        except Exception:
            pass
        ids = following_ids(request.user) + [request.user.pk]
        return self.paginate_posts(request, Post.objects.filter(author_id__in=ids, parent=None))


class LocalFeedView(PostListMixin, APIView):
    """Posts from people in the same city who chose to join the local feed."""

    def get(self, request):
        profile = Profile.objects.filter(user=request.user).first()
        if not profile or not profile.location:
            return Response({"detail": "Add your city in Privacy and security to see local posts."}, status=400)
        return self.paginate_posts(
            request, Post.objects.filter(location=profile.location.lower(), parent=None)
        )


class PollFeedView(PostListMixin, APIView):
    """Polls and quizzes from everyone, newest first."""

    def get(self, request):
        return self.paginate_posts(request, Post.objects.filter(parent=None).exclude(poll__isnull=True))


class HashtagView(PostListMixin, APIView):
    def get(self, request, tag):
        tag = tag.lower().lstrip("#")[:50]
        return self.paginate_posts(request, Post.objects.filter(tag_index__contains=f" {tag} ", parent=None))


class PostListCreateView(PostListMixin, APIView):
    def get(self, request):
        qs = Post.objects.filter(parent=None)
        author = request.query_params.get("author")
        if request.query_params.get("polls"):
            qs = qs.exclude(poll__isnull=True)
        if author:
            return self.paginate_posts(request, qs.filter(author_username__iexact=author), mutes=False)
        return self.paginate_posts(request, qs)

    def post(self, request):
        text = str(request.data.get("text", "")).strip()
        media = request.data.get("media_urls") or []
        if not valid_media_urls(media):
            return Response({"errors": {"media": "Attach up to 4 uploaded files."}}, status=400)
        poll, poll_error = clean_poll(request.data.get("poll"))
        if poll_error:
            return Response({"errors": {"poll": poll_error}}, status=400)

        quote_of = None
        if request.data.get("quote_of"):
            quote_of = get_post_or_404(request.data["quote_of"], request.user)
            if quote_of.visibility != "public":
                return Response({"detail": "Followers-only posts can't be quoted."}, status=400)
        if not text and not media and not poll:
            return Response({"errors": {"text": "Write something first."}}, status=400)
        if len(text) > MAX_LEN:
            return Response({"errors": {"text": f"Posts can be up to {MAX_LEN} characters."}}, status=400)

        visibility = request.data.get("visibility", "public")
        if visibility not in ("public", "followers"):
            return Response({"errors": {"visibility": "Choose public or followers."}}, status=400)
        warning = str(request.data.get("content_warning", "")).strip()[:100]

        parent = None
        if request.data.get("parent_id"):
            parent = get_post_or_404(request.data["parent_id"], request.user)

        post = create_post(
            request.user, text, media, parent, poll, repost_of=quote_of,
            visibility=visibility, content_warning=warning,
        )
        return Response(single(post, request.user), status=201)


class PostDetailView(APIView):
    def get(self, request, pk):
        return Response(single(get_post_or_404(pk, request.user), request.user))

    def patch(self, request, pk):
        """Edit the text within 30 minutes. The earlier version is kept in the history."""
        post = get_post_or_404(pk, request.user)
        if post.author_id != request.user.pk:
            return Response({"detail": "You can only edit your own posts."}, status=403)
        if timezone.now() - post.created_at > EDIT_WINDOW:
            return Response({"detail": "Posts can only be edited within 30 minutes."}, status=400)
        if post.repost_of_id and not post.text:
            return Response({"detail": "A plain repost can't be edited."}, status=400)
        text = str(request.data.get("text", "")).strip()
        if not text and not post.media_urls and not post.poll:
            return Response({"errors": {"text": "Write something first."}}, status=400)
        if len(text) > MAX_LEN:
            return Response({"errors": {"text": f"Posts can be up to {MAX_LEN} characters."}}, status=400)
        if text == post.text:
            return Response(single(post, request.user))

        post.edit_history = (post.edit_history or [])[-9:] + [{"text": post.text, "at": timezone.now().isoformat()}]
        post.text = text
        post.hashtags = extract_hashtags(text)
        post.tag_index = tag_index(post.hashtags)
        post.mentions = extract_mentions(text)
        post.edited_at = timezone.now()
        post.save()
        return Response(single(post, request.user))

    def delete(self, request, pk):
        post = get_post_or_404(pk)
        if post.author_id != request.user.pk:
            return Response({"detail": "You can only delete your own posts."}, status=403)
        if post.parent_id:
            Post.objects.filter(pk=post.parent_id).update(reply_count=F("reply_count") - 1)
        if post.repost_of_id:
            Post.objects.filter(pk=post.repost_of_id).update(repost_count=F("repost_count") - 1)
        post.delete()
        return Response(status=204)


class PostHistoryView(APIView):
    def get(self, request, pk):
        post = get_post_or_404(pk, request.user)
        return Response(
            {"current": post.text, "edited_at": post.edited_at.isoformat() if post.edited_at else None,
             "versions": post.edit_history or []}
        )


class ReplyListView(PostListMixin, APIView):
    def get(self, request, pk):
        post = get_post_or_404(pk, request.user)
        return self.paginate_posts(request, Post.objects.filter(parent=post))


class LikeView(APIView):
    """Toggle: likes if not liked, unlikes if already liked."""

    def post(self, request, pk):
        post = get_post_or_404(pk, request.user)
        like, created = Like.objects.get_or_create(user=request.user, post=post)
        if created:
            Post.objects.filter(pk=post.pk).update(like_count=F("like_count") + 1)
            notify(post.author, request.user, Notification.LIKE, post)
        else:
            like.delete()
            Post.objects.filter(pk=post.pk).update(like_count=F("like_count") - 1)
        post.refresh_from_db()
        return Response({"liked": created, "like_count": post.like_count})


class RepostView(APIView):
    """Toggle a plain repost (no added text). Use the quote_of field on POST /posts/ to quote."""

    def post(self, request, pk):
        original = get_post_or_404(pk, request.user)
        existing = Post.objects.filter(author=request.user, repost_of=original, text="").first()
        if existing:
            existing.delete()
            Post.objects.filter(pk=original.pk).update(repost_count=F("repost_count") - 1)
            original.refresh_from_db()
            return Response({"reposted": False, "repost_count": original.repost_count})
        if original.visibility != "public":
            return Response({"detail": "Followers-only posts can't be reposted."}, status=400)
        create_post(request.user, "", repost_of=original)
        original.refresh_from_db()
        return Response({"reposted": True, "repost_count": original.repost_count})


class VoteView(APIView):
    def post(self, request, pk):
        post = get_post_or_404(pk, request.user)
        if not post.poll:
            return Response({"detail": "This post has no poll."}, status=400)
        if datetime.fromisoformat(post.poll["ends_at"]) < timezone.now():
            return Response({"detail": "This poll has ended."}, status=400)
        option = request.data.get("option")
        if not isinstance(option, int) or isinstance(option, bool) or not 0 <= option < len(post.poll["options"]):
            return Response({"detail": "Choose one of the options."}, status=400)
        _, created = PollVote.objects.get_or_create(
            user=request.user, post=post, defaults={"option": option}
        )
        if not created:
            return Response({"detail": "You already voted in this poll."}, status=400)
        return Response(single(post, request.user))
