from django.urls import path

from . import views

urlpatterns = [
    path("events/", views.EventListCreateView.as_view()),
    path("events/<str:pk>/", views.EventDetailView.as_view()),
    path("events/<str:pk>/rsvp/", views.RsvpView.as_view()),
]
