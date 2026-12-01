from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path, re_path


def health(request):
    """For load balancers and uptime checks."""
    return JsonResponse({"status": "ok"})


def api_not_found(request, *args, **kwargs):
    return JsonResponse({"detail": "Not found."}, status=404)


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", health),
    path("api/", include("accounts.urls")),
    path("api/", include("posts.urls")),
    path("api/", include("notifications.urls")),
    path("api/", include("events.urls")),
    path("api/", include("content.urls")),
    path("api/", include("chat.urls")),
    path("api/", include("safety.urls")),
    re_path(r"^api/.*$", api_not_found),  # unknown API paths get JSON, not an HTML page
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
