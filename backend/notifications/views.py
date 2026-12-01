from rest_framework.pagination import CursorPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Notification
from .utils import send_event_reminders


class NotificationPagination(CursorPagination):
    page_size = 30
    ordering = "-created_at"


def notification_dict(n):
    return {
        "id": str(n.pk),
        "type": n.type,
        "actor": {"id": str(n.actor_id), "username": n.actor_username},
        "post_id": str(n.post_id) if n.post_id else None,
        "snippet": n.snippet,
        "read": n.read,
        "created_at": n.created_at.isoformat(),
    }


class NotificationListView(APIView):
    def get(self, request):
        paginator = NotificationPagination()
        page = paginator.paginate_queryset(
            Notification.objects.filter(user=request.user), request, view=self
        )
        return paginator.get_paginated_response([notification_dict(n) for n in page])


class UnreadCountView(APIView):
    def get(self, request):
        try:
            send_event_reminders(request.user)
        except Exception:
            pass  # reminders must never break the badge
        return Response({"count": Notification.objects.filter(user=request.user, read=False).count()})


class MarkReadView(APIView):
    def post(self, request):
        Notification.objects.filter(user=request.user, read=False).update(read=True)
        return Response({"count": 0})
