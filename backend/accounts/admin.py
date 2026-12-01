from django.contrib import admin

from .models import Device, Follow, Profile


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "email_verified", "is_private", "followers_count", "following_count", "totp_enabled")
    search_fields = ("user__username", "user__email")
    list_filter = ("email_verified", "is_private", "totp_enabled")


admin.site.register(Follow)
admin.site.register(Device)
