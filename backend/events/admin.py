from django.contrib import admin

from .models import RSVP, Event


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ("title", "host_username", "starts_at")


admin.site.register(RSVP)
