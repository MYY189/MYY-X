"""One WebSocket per browser tab at /ws/. The client connects, then sends
{"type": "auth", "token": "<access token>"} as its first message (so tokens never appear
in URLs or server logs). After that it receives live events: new messages, read receipts,
typing indicators, and notification pings."""
import asyncio

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db.models import Q
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import AccessToken

from accounts.authentication import is_revoked

from .models import Conversation

User = get_user_model()
AUTH_TIMEOUT_SECONDS = 5


@database_sync_to_async
def user_for_token(raw):
    try:
        token = AccessToken(raw)
        user = User.objects.filter(pk=token["user_id"]).first()
    except (TokenError, KeyError, ValueError, ValidationError):
        return None
    if user is None or not user.is_active or is_revoked(user, token):
        return None
    return user


@database_sync_to_async
def other_participant(conversation_id, user):
    try:
        conversation = Conversation.objects.filter(Q(user_a=user) | Q(user_b=user), pk=conversation_id).first()
    except (ValidationError, ValueError):
        return None
    if conversation is None:
        return None
    return conversation.user_b_id if conversation.user_a_id == user.pk else conversation.user_a_id


class MYYConsumer(AsyncJsonWebsocketConsumer):
    user = None
    group = None
    auth_task = None

    async def connect(self):
        await self.accept()
        self.auth_task = asyncio.create_task(self._close_if_unauthenticated())

    async def _close_if_unauthenticated(self):
        await asyncio.sleep(AUTH_TIMEOUT_SECONDS)
        if self.user is None:
            await self.close(code=4401)

    async def disconnect(self, code):
        if self.auth_task:
            self.auth_task.cancel()
        if self.group:
            await self.channel_layer.group_discard(self.group, self.channel_name)

    async def receive_json(self, content, **kwargs):
        kind = content.get("type")

        if self.user is None:
            if kind != "auth":
                await self.close(code=4401)
                return
            user = await user_for_token(str(content.get("token", "")))
            if user is None:
                await self.close(code=4401)
                return
            self.user = user
            self.group = f"user_{user.pk}"
            await self.channel_layer.group_add(self.group, self.channel_name)
            await self.send_json({"type": "ready"})
            return

        if kind == "ping":
            await self.send_json({"type": "pong"})
        elif kind == "typing":
            other_id = await other_participant(content.get("conversation"), self.user)
            if other_id is not None:
                await self.channel_layer.group_send(
                    f"user_{other_id}",
                    {
                        "type": "push",
                        "payload": {
                            "type": "typing",
                            "conversation": str(content.get("conversation")),
                            "from": self.user.username,
                        },
                    },
                )

    async def push(self, event):
        await self.send_json(event["payload"])
