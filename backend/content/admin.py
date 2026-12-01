from django.contrib import admin

from .models import Article, ScheduledPost, Story

admin.site.register([Article, ScheduledPost, Story])
