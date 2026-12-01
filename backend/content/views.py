from datetime import timedelta, timezone as dt_timezone

from django.core.exceptions import ValidationError
from django.http import Http404
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework.pagination import CursorPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Follow
from posts.uploads import valid_media_urls

from .models import Article, ScheduledPost, Story
from .services import publish_due


def aware(value):
    return timezone.make_aware(value, dt_timezone.utc) if timezone.is_naive(value) else value


def one_of_ours(url):
    return valid_media_urls([url])


# ---------- Stories ----------
def story_dict(s):
    return {"id": str(s.pk), "text": s.text, "media_url": s.media_url, "created_at": s.created_at.isoformat()}


class StoryListCreateView(APIView):
    def get(self, request):
        ids = list(Follow.objects.filter(follower=request.user).values_list("following_id", flat=True))
        ids.append(request.user.pk)
        active = Story.objects.filter(author_id__in=ids, expires_at__gt=timezone.now()).order_by("created_at")
        groups = {}
        for s in active:
            group = groups.setdefault(s.author_id, {"author": {"id": str(s.author_id), "username": s.author_username}, "stories": []})
            group["stories"].append(story_dict(s))
        # whoever posted most recently first, then your own moved to the front
        ordered = sorted(groups.values(), key=lambda g: g["stories"][-1]["created_at"], reverse=True)
        ordered.sort(key=lambda g: g["author"]["id"] != str(request.user.pk))
        return Response(ordered)

    def post(self, request):
        text = str(request.data.get("text", "")).strip()
        media_url = str(request.data.get("media_url", "")).strip()
        if media_url and not one_of_ours(media_url):
            return Response({"detail": "Use an image you uploaded."}, status=400)
        if not text and not media_url:
            return Response({"detail": "Add a note or a photo."}, status=400)
        if len(text) > 200:
            return Response({"detail": "Keep your story note under 200 characters."}, status=400)
        now = timezone.now()
        story = Story.objects.create(
            author=request.user, author_username=request.user.username, text=text,
            media_url=media_url, expires_at=now + timedelta(hours=24),
        )
        return Response(story_dict(story), status=201)


class StoryDetailView(APIView):
    def delete(self, request, pk):
        try:
            story = Story.objects.get(pk=pk, author=request.user)
        except (Story.DoesNotExist, ValidationError, ValueError):
            raise Http404
        story.delete()
        return Response(status=204)


# ---------- Articles ----------
class ArticlePagination(CursorPagination):
    page_size = 15
    ordering = "-created_at"


def article_dict(a, full=False):
    data = {
        "id": str(a.pk),
        "title": a.title,
        "author": {"id": str(a.author_id), "username": a.author_username},
        "cover_url": a.cover_url,
        "created_at": a.created_at.isoformat(),
        "excerpt": a.body[:180],
    }
    if full:
        data["body"] = a.body
    return data


def get_article_or_404(pk):
    try:
        return Article.objects.get(pk=pk)
    except (Article.DoesNotExist, ValidationError, ValueError):
        raise Http404


class ArticleListCreateView(APIView):
    def get(self, request):
        paginator = ArticlePagination()
        page = paginator.paginate_queryset(Article.objects.all(), request, view=self)
        return paginator.get_paginated_response([article_dict(a) for a in page])

    def post(self, request):
        title = str(request.data.get("title", "")).strip()
        body = str(request.data.get("body", "")).strip()
        cover = str(request.data.get("cover_url", "")).strip()
        errors = {}
        if not title or len(title) > 120:
            errors["title"] = "Add a title of up to 120 characters."
        if len(body) < 20 or len(body) > 20000:
            errors["body"] = "Write between 20 and 20,000 characters."
        if cover and not one_of_ours(cover):
            errors["cover_url"] = "Use an image you uploaded."
        if errors:
            return Response({"errors": errors}, status=400)
        article = Article.objects.create(
            author=request.user, author_username=request.user.username, title=title, body=body, cover_url=cover
        )
        return Response(article_dict(article, full=True), status=201)


class ArticleDetailView(APIView):
    def get(self, request, pk):
        return Response(article_dict(get_article_or_404(pk), full=True))

    def delete(self, request, pk):
        article = get_article_or_404(pk)
        if article.author_id != request.user.pk:
            return Response({"detail": "You can only delete your own articles."}, status=403)
        article.delete()
        return Response(status=204)


# ---------- Scheduled posts and series ----------
def scheduled_dict(item):
    return {
        "id": str(item.pk),
        "text": item.text,
        "publish_at": item.publish_at.isoformat(),
        "repeat": item.repeat,
        "active": item.active,
        "times_published": item.times_published,
    }


class ScheduledListCreateView(APIView):
    def get(self, request):
        publish_due()
        items = ScheduledPost.objects.filter(author=request.user).order_by("publish_at")
        return Response([scheduled_dict(i) for i in items])

    def post(self, request):
        text = str(request.data.get("text", "")).strip()
        repeat = request.data.get("repeat", "none")
        when = parse_datetime(str(request.data.get("publish_at", "")))
        errors = {}
        if not text or len(text) > 280:
            errors["text"] = "Write between 1 and 280 characters."
        if repeat not in ("none", "daily", "weekly"):
            errors["repeat"] = "Choose once, daily, or weekly."
        if when is None:
            errors["publish_at"] = "Choose when to publish."
        elif aware(when) <= timezone.now():
            errors["publish_at"] = "Pick a time in the future."
        if errors:
            return Response({"errors": errors}, status=400)
        item = ScheduledPost.objects.create(author=request.user, text=text, publish_at=aware(when), repeat=repeat)
        return Response(scheduled_dict(item), status=201)


class ScheduledDetailView(APIView):
    def delete(self, request, pk):
        try:
            item = ScheduledPost.objects.get(pk=pk, author=request.user)
        except (ScheduledPost.DoesNotExist, ValidationError, ValueError):
            raise Http404
        item.delete()
        return Response(status=204)
