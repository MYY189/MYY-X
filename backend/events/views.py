from datetime import timedelta, timezone as dt_timezone

from django.core.exceptions import ValidationError
from django.http import Http404
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import RSVP, Event


def get_event_or_404(pk):
    try:
        return Event.objects.get(pk=pk)
    except (Event.DoesNotExist, ValidationError, ValueError):
        raise Http404


def event_dicts(events, user):
    ids = [e.pk for e in events]
    going, interested, mine = {}, {}, {}
    if ids:
        for event_id, uid, status in RSVP.objects.filter(event_id__in=ids).values_list("event_id", "user_id", "status"):
            bucket = going if status == RSVP.GOING else interested
            bucket[event_id] = bucket.get(event_id, 0) + 1
            if uid == user.pk:
                mine[event_id] = status
    return [
        {
            "id": str(e.pk),
            "title": e.title,
            "description": e.description,
            "location": e.location,
            "starts_at": e.starts_at.isoformat(),
            "host": {"id": str(e.host_id), "username": e.host_username},
            "going": going.get(e.pk, 0),
            "interested": interested.get(e.pk, 0),
            "my_rsvp": mine.get(e.pk),
            "is_host": e.host_id == user.pk,
        }
        for e in events
    ]


class EventListCreateView(APIView):
    def get(self, request):
        # Events stay listed for an hour after they start.
        upcoming = Event.objects.filter(starts_at__gte=timezone.now() - timedelta(hours=1)).order_by("starts_at")[:50]
        return Response(event_dicts(list(upcoming), request.user))

    def post(self, request):
        title = str(request.data.get("title", "")).strip()
        description = str(request.data.get("description", "")).strip()
        location = str(request.data.get("location", "")).strip()
        starts_at = parse_datetime(str(request.data.get("starts_at", "")))
        errors = {}
        if not title or len(title) > 80:
            errors["title"] = "Add a title of up to 80 characters."
        if len(description) > 500:
            errors["description"] = "Keep the description under 500 characters."
        if len(location) > 80:
            errors["location"] = "Keep the location under 80 characters."
        if starts_at is None:
            errors["starts_at"] = "Choose a start date and time."
        elif timezone.is_naive(starts_at):
            starts_at = timezone.make_aware(starts_at, dt_timezone.utc)
        if starts_at is not None and starts_at <= timezone.now():
            errors["starts_at"] = "The start time must be in the future."
        if errors:
            return Response({"errors": errors}, status=400)

        event = Event.objects.create(
            host=request.user, host_username=request.user.username, title=title,
            description=description, location=location, starts_at=starts_at,
        )
        RSVP.objects.create(user=request.user, event=event, status=RSVP.GOING)  # hosts go
        return Response(event_dicts([event], request.user)[0], status=201)


class EventDetailView(APIView):
    def get(self, request, pk):
        return Response(event_dicts([get_event_or_404(pk)], request.user)[0])

    def delete(self, request, pk):
        event = get_event_or_404(pk)
        if event.host_id != request.user.pk:
            return Response({"detail": "Only the host can cancel an event."}, status=403)
        event.delete()
        return Response(status=204)


class RsvpView(APIView):
    """status: going, interested, or none (to remove your reply)."""

    def post(self, request, pk):
        event = get_event_or_404(pk)
        status = request.data.get("status")
        if status not in (RSVP.GOING, RSVP.INTERESTED, "none"):
            return Response({"detail": "Choose going, interested, or none."}, status=400)
        existing = RSVP.objects.filter(user=request.user, event=event).first()
        if status == "none":
            if existing:
                existing.delete()
        elif existing:
            existing.status = status
            existing.reminded = False
            existing.save()
        else:
            RSVP.objects.create(user=request.user, event=event, status=status)
        return Response(event_dicts([event], request.user)[0])
