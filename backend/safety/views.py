from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db.models import F
from django.http import Http404
from django.utils import timezone
from rest_framework import permissions
from rest_framework.pagination import CursorPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Follow, Profile
from posts.models import Post

from .models import Block, Mute, MutedWord, Report

User = get_user_model()


def get_user_or_404(username):
    try:
        return User.objects.get(username__iexact=username)
    except User.DoesNotExist:
        raise Http404


def drop_follow(follower, following):
    link = Follow.objects.filter(follower=follower, following=following).first()
    if link is None:
        return
    if link.status == "accepted":
        Profile.objects.filter(user=following).update(followers_count=F("followers_count") - 1)
        Profile.objects.filter(user=follower).update(following_count=F("following_count") - 1)
    link.delete()


class BlockView(APIView):
    """Toggle. Blocking also removes any follow in either direction."""

    def post(self, request, username):
        target = get_user_or_404(username)
        if target.pk == request.user.pk:
            return Response({"detail": "You can't block yourself."}, status=400)
        existing = Block.objects.filter(blocker=request.user, blocked=target).first()
        if existing:
            existing.delete()
            return Response({"blocked": False})
        Block.objects.create(blocker=request.user, blocked=target)
        drop_follow(request.user, target)
        drop_follow(target, request.user)
        return Response({"blocked": True})


class MuteView(APIView):
    """Toggle. Muting hides someone from your feeds without telling them."""

    def post(self, request, username):
        target = get_user_or_404(username)
        if target.pk == request.user.pk:
            return Response({"detail": "You can't mute yourself."}, status=400)
        existing = Mute.objects.filter(user=request.user, muted=target).first()
        if existing:
            existing.delete()
            return Response({"muted": False})
        Mute.objects.create(user=request.user, muted=target)
        return Response({"muted": True})


class BlockListView(APIView):
    def get(self, request):
        blocked = Block.objects.filter(blocker=request.user).order_by("-created_at")
        mutes = Mute.objects.filter(user=request.user).order_by("-created_at")
        return Response(
            {
                "blocked": [User.objects.get(pk=b.blocked_id).username for b in blocked],
                "muted": [User.objects.get(pk=m.muted_id).username for m in mutes],
            }
        )


class MutedWordView(APIView):
    def get(self, request):
        return Response(
            [{"id": str(w.pk), "word": w.word} for w in MutedWord.objects.filter(user=request.user)]
        )

    def post(self, request):
        word = str(request.data.get("word", "")).strip().lower()
        if not 2 <= len(word) <= 40:
            return Response({"detail": "Use 2 to 40 characters."}, status=400)
        if MutedWord.objects.filter(user=request.user).count() >= 30:
            return Response({"detail": "You can mute up to 30 words."}, status=400)
        item, created = MutedWord.objects.get_or_create(user=request.user, word=word)
        return Response({"id": str(item.pk), "word": item.word}, status=201 if created else 200)


class MutedWordDetailView(APIView):
    def delete(self, request, pk):
        try:
            MutedWord.objects.get(pk=pk, user=request.user).delete()
        except (MutedWord.DoesNotExist, ValidationError, ValueError):
            raise Http404
        return Response(status=204)


class ReportCreateView(APIView):
    """Report a post (post_id) or an account (username)."""

    def post(self, request):
        reason = request.data.get("reason")
        if reason not in Report.REASONS:
            return Response({"detail": "Choose a reason for the report."}, status=400)
        details = str(request.data.get("details", "")).strip()[:500]

        post = reported = None
        if request.data.get("post_id"):
            try:
                post = Post.objects.get(pk=request.data["post_id"])
            except (Post.DoesNotExist, ValidationError, ValueError):
                raise Http404
            reported = post.author
        elif request.data.get("username"):
            reported = get_user_or_404(str(request.data["username"]))
        else:
            return Response({"detail": "Say which post or account you are reporting."}, status=400)
        if reported.pk == request.user.pk:
            return Response({"detail": "You can't report yourself."}, status=400)

        already = Report.objects.filter(
            reporter=request.user, post=post, reported_user=reported, status=Report.OPEN
        ).exists()
        if not already:
            Report.objects.create(
                reporter=request.user, post=post, reported_user=reported, reason=reason,
                details=details, post_text=post.text if post else "",
            )
        return Response({"reported": True}, status=201)


# ---------- Staff moderation ----------
class IsStaff(permissions.BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_staff)


class ReportPagination(CursorPagination):
    page_size = 25
    ordering = "-created_at"


def report_dict(r):
    return {
        "id": str(r.pk),
        "reason": r.reason,
        "details": r.details,
        "status": r.status,
        "reporter": User.objects.get(pk=r.reporter_id).username,
        "reported_user": User.objects.get(pk=r.reported_user_id).username if r.reported_user_id else None,
        "post_id": str(r.post_id) if r.post_id else None,
        "post_text": r.post_text,
        "resolution_note": r.resolution_note,
        "created_at": r.created_at.isoformat(),
    }


class AdminReportListView(APIView):
    permission_classes = [IsStaff]

    def get(self, request):
        qs = Report.objects.filter(status=request.query_params.get("status", "open"))
        paginator = ReportPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        return paginator.get_paginated_response([report_dict(r) for r in page])


class AdminReportResolveView(APIView):
    """action: dismiss, remove_post, or suspend_user."""

    permission_classes = [IsStaff]

    def post(self, request, pk):
        try:
            report = Report.objects.get(pk=pk)
        except (Report.DoesNotExist, ValidationError, ValueError):
            raise Http404
        action = request.data.get("action")
        if action not in ("dismiss", "remove_post", "suspend_user"):
            return Response({"detail": "Choose dismiss, remove_post, or suspend_user."}, status=400)

        if action == "remove_post" and report.post_id:
            Post.objects.filter(pk=report.post_id).delete()
        if action == "suspend_user" and report.reported_user_id:
            target = User.objects.get(pk=report.reported_user_id)
            if target.is_staff:
                return Response({"detail": "Staff accounts can't be suspended here."}, status=400)
            target.is_active = False
            target.save()
            Profile.objects.filter(user=target).update(tokens_valid_after=timezone.now())

        report.status = Report.DISMISSED if action == "dismiss" else Report.RESOLVED
        report.resolution_note = str(request.data.get("note", ""))[:300] or action
        report.resolved_by = request.user
        report.save()
        return Response(report_dict(report))


class AdminStatsView(APIView):
    permission_classes = [IsStaff]

    def get(self, request):
        week = timezone.now() - timedelta(days=7)
        return Response(
            {
                "users": User.objects.count(),
                "new_users_7d": User.objects.filter(date_joined__gte=week).count(),
                "posts": Post.objects.count(),
                "posts_7d": Post.objects.filter(created_at__gte=week).count(),
                "open_reports": Report.objects.filter(status=Report.OPEN).count(),
            }
        )
