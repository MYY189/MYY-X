from django.contrib import admin

from .models import Bookmark, BookmarkFolder, Like, PollVote, Post


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ("author_username", "text", "visibility", "like_count", "created_at")
    search_fields = ("author_username", "text")
    list_filter = ("visibility",)


admin.site.register([Like, PollVote, Bookmark, BookmarkFolder])
