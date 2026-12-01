from django.urls import path

from . import views

urlpatterns = [
    path("safety/block/<str:username>/", views.BlockView.as_view()),
    path("safety/mute/<str:username>/", views.MuteView.as_view()),
    path("safety/blocked/", views.BlockListView.as_view()),
    path("safety/muted-words/", views.MutedWordView.as_view()),
    path("safety/muted-words/<str:pk>/", views.MutedWordDetailView.as_view()),
    path("reports/", views.ReportCreateView.as_view()),
    path("admin-api/reports/", views.AdminReportListView.as_view()),
    path("admin-api/reports/<str:pk>/resolve/", views.AdminReportResolveView.as_view()),
    path("admin-api/stats/", views.AdminStatsView.as_view()),
]
