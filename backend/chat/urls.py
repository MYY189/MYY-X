from django.urls import path

from . import views

urlpatterns = [
    path("conversations/", views.ConversationListCreateView.as_view()),
    path("conversations/<str:pk>/messages/", views.MessageListCreateView.as_view()),
    path("conversations/<str:pk>/messages/<str:message_id>/", views.MessageDetailView.as_view()),
    path("conversations/<str:pk>/read/", views.MarkReadView.as_view()),
    path("chat/unread-count/", views.ChatUnreadView.as_view()),
]
