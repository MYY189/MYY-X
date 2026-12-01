from django.urls import re_path

from .consumers import MYYConsumer

websocket_urlpatterns = [re_path(r"^ws/$", MYYConsumer.as_asgi())]
