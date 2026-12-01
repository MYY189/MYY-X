from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.db.models import Q
from django.http import Http404
from django.utils import timezone
from rest_framework.pagination import CursorPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from notifications.realtime import push
from posts.uploads import valid_media_urls
from safety.utils import is_blocked_between

from .models import Conversation, Message

User = get_user_model()
MAX_LEN = 2000


def pair(a, b):
    return sorted([a, b], key=lambda u: str(u.pk))


def get_conversation_or_404(pk, user):
    try:
        conversation = Conversation.objects.get(Q(user_a=user) | Q(user_b=user), pk=pk)
    except (Conversation.DoesNotExist, ValidationError, ValueError):
        raise Http404
    return conversation


def other_user(conversation, user):
    other_id = conversation.user_b_id if conversation.user_a_id == user.pk else conversation.user_a_id
    return User.objects.get(pk=other_id)


def message_dict(m, sender_name):
    return {
        "id": str(m.pk),
        "conversation": str(m.conversation_id),
        "sender": {"id": str(m.sender_id), "username": sender_name},
        "text": m.text,
        "media_url": m.media_url,
        "created_at": m.created_at.isoformat(),
        "read_at": m.read_at.isoformat() if m.read_at else None,
    }


def unread_for(conversation, user):
    return Message.objects.filter(conversation=conversation, read_at=None).exclude(sender=user).count()


def conversation_dict(conversation, user):
    other = other_user(conversation, user)
    last = Message.objects.filter(conversation=conversation).order_by("-created_at").first()
    return {
        "id": str(conversation.pk),
        "with": {
            "id": str(other.pk),
            "username": other.username,
            "display_name": f"{other.first_name} {other.last_name}".strip() or other.username,
        },
        "last_message": message_dict(last, User.objects.get(pk=last.sender_id).username) if last else None,
        "unread": unread_for(conversation, user),
        "last_message_at": conversation.last_message_at.isoformat(),
    }


class ConversationListCreateView(APIView):
    def get(self, request):
        mine = Conversation.objects.filter(Q(user_a=request.user) | Q(user_b=request.user))
        return Response([conversation_dict(c, request.user) for c in mine.order_by("-last_message_at")[:30]])

    def post(self, request):
        username = str(request.data.get("username", "")).strip()
        other = User.objects.filter(username__iexact=username, is_active=True).first() if username else None
        if other is None:
            raise Http404
        if other.pk == request.user.pk:
            return Response({"detail": "You can't message yourself."}, status=400)
        if is_blocked_between(request.user, other):
            return Response({"detail": "You can't message this account."}, status=403)

        a, b = pair(request.user, other)
        conversation = Conversation.objects.filter(user_a=a, user_b=b).first()
        if conversation is None:
            try:
                conversation = Conversation.objects.create(user_a=a, user_b=b)
            except IntegrityError:  # both people started it at the same moment
                conversation = Conversation.objects.get(user_a=a, user_b=b)
        return Response(conversation_dict(conversation, request.user), status=201)


class MessagePagination(CursorPagination):
    page_size = 40
    ordering = "-created_at"


class MessageListCreateView(APIView):
    def get(self, request, pk):
        conversation = get_conversation_or_404(pk, request.user)
        paginator = MessagePagination()
        page = paginator.paginate_queryset(Message.objects.filter(conversation=conversation), request, view=self)
        names = {u.pk: u.username for u in User.objects.filter(pk__in={m.sender_id for m in page})}
        return paginator.get_paginated_response([message_dict(m, names.get(m.sender_id, "")) for m in page])

    def post(self, request, pk):
        conversation = get_conversation_or_404(pk, request.user)
        other = other_user(conversation, request.user)
        if is_blocked_between(request.user, other) or not other.is_active:
            return Response({"detail": "You can't message this account."}, status=403)

        text = str(request.data.get("text", "")).strip()
        media_url = str(request.data.get("media_url", "")).strip()
        if media_url and not valid_media_urls([media_url]):
            return Response({"detail": "Use a file you uploaded."}, status=400)
        if not text and not media_url:
            return Response({"detail": "Write a message first."}, status=400)
        if len(text) > MAX_LEN:
            return Response({"detail": f"Messages can be up to {MAX_LEN} characters."}, status=400)

        message = Message.objects.create(
            conversation=conversation, sender=request.user, text=text, media_url=media_url
        )
        Conversation.objects.filter(pk=conversation.pk).update(last_message_at=message.created_at)

        data = message_dict(message, request.user.username)
        event = {"type": "message", "conversation": str(conversation.pk), "message": data}
        push(other.pk, event)
        push(request.user.pk, event)  # the sender's other tabs and devices
        return Response(data, status=201)


class MessageDetailView(APIView):
    def delete(self, request, pk, message_id):
        conversation = get_conversation_or_404(pk, request.user)
        try:
            message = Message.objects.get(pk=message_id, conversation=conversation, sender=request.user)
        except (Message.DoesNotExist, ValidationError, ValueError):
            raise Http404
        message.delete()
        event = {"type": "deleted", "conversation": str(conversation.pk), "message_id": message_id}
        push(other_user(conversation, request.user).pk, event)
        return Response(status=204)


class MarkReadView(APIView):
    def post(self, request, pk):
        conversation = get_conversation_or_404(pk, request.user)
        updated = Message.objects.filter(conversation=conversation, read_at=None).exclude(
            sender=request.user
        ).update(read_at=timezone.now())
        if updated:
            push(
                other_user(conversation, request.user).pk,
                {"type": "read", "conversation": str(conversation.pk), "by": request.user.username},
            )
        return Response({"marked": updated})


class ChatUnreadView(APIView):
    def get(self, request):
        ids = list(
            Conversation.objects.filter(Q(user_a=request.user) | Q(user_b=request.user)).values_list("pk", flat=True)
        )
        count = (
            Message.objects.filter(conversation_id__in=ids, read_at=None).exclude(sender=request.user).count()
            if ids
            else 0
        )
        return Response({"count": count})
