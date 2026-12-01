from django.contrib import admin

from .models import Block, Mute, MutedWord, Report


@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    list_display = ("reason", "status", "reporter", "reported_user", "created_at")
    list_filter = ("status", "reason")


admin.site.register([Block, Mute, MutedWord])
