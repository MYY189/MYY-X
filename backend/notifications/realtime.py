import logging

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer

log = logging.getLogger(__name__)


def push(user_id, payload):
    """Send a small event to every open WebSocket of this user. Never raises: if the channel
    layer (Redis) is down, the app still works and clients just fall back to polling."""
    try:
        layer = get_channel_layer()
        if layer is not None:
            async_to_sync(layer.group_send)(f"user_{user_id}", {"type": "push", "payload": payload})
    except Exception:  # noqa: BLE001
        log.warning("realtime push failed", exc_info=True)
