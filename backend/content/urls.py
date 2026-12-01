from django.urls import path

from . import views

urlpatterns = [
    path("stories/", views.StoryListCreateView.as_view()),
    path("stories/<str:pk>/", views.StoryDetailView.as_view()),
    path("articles/", views.ArticleListCreateView.as_view()),
    path("articles/<str:pk>/", views.ArticleDetailView.as_view()),
    path("scheduled/", views.ScheduledListCreateView.as_view()),
    path("scheduled/<str:pk>/", views.ScheduledDetailView.as_view()),
]
