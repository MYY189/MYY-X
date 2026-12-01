from django.core.exceptions import ValidationError
from django.http import Http404
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Bookmark, BookmarkFolder, Post
from .views import PostListMixin, get_post_or_404


def get_folder_or_404(pk, user):
    try:
        return BookmarkFolder.objects.get(pk=pk, user=user)
    except (BookmarkFolder.DoesNotExist, ValidationError, ValueError):
        raise Http404


class BookmarkToggleView(APIView):
    """Save a post (optionally into a folder), move it to another folder, or remove it."""

    def post(self, request, pk):
        post = get_post_or_404(pk, request.user)
        folder = get_folder_or_404(request.data["folder_id"], request.user) if request.data.get("folder_id") else None
        existing = Bookmark.objects.filter(user=request.user, post=post).first()
        if existing:
            if folder and existing.folder_id != folder.pk:
                existing.folder = folder
                existing.save()
                return Response({"bookmarked": True})
            existing.delete()
            return Response({"bookmarked": False})
        Bookmark.objects.create(user=request.user, post=post, folder=folder)
        return Response({"bookmarked": True})


class BookmarkListView(PostListMixin, APIView):
    def get(self, request):
        rows = Bookmark.objects.filter(user=request.user)
        folder = request.query_params.get("folder")
        if folder == "none":
            rows = rows.filter(folder=None)
        elif folder:
            rows = rows.filter(folder=get_folder_or_404(folder, request.user))
        ids = list(rows.order_by("-created_at").values_list("post_id", flat=True)[:300])
        return self.paginate_posts(request, Post.objects.filter(pk__in=ids))


class FolderListCreateView(APIView):
    def get(self, request):
        counts = {}
        for folder_id in Bookmark.objects.filter(user=request.user).values_list("folder_id", flat=True):
            counts[folder_id] = counts.get(folder_id, 0) + 1
        folders = BookmarkFolder.objects.filter(user=request.user).order_by("name")
        return Response(
            {
                "total": sum(counts.values()),
                "unsorted": counts.get(None, 0),
                "folders": [{"id": str(f.pk), "name": f.name, "count": counts.get(f.pk, 0)} for f in folders],
            }
        )

    def post(self, request):
        name = str(request.data.get("name", "")).strip()
        if not name or len(name) > 40:
            return Response({"detail": "Give the folder a name of up to 40 characters."}, status=400)
        if BookmarkFolder.objects.filter(user=request.user, name__iexact=name).exists():
            return Response({"detail": "You already have a folder with that name."}, status=400)
        folder = BookmarkFolder.objects.create(user=request.user, name=name)
        return Response({"id": str(folder.pk), "name": folder.name, "count": 0}, status=201)


class FolderDetailView(APIView):
    def delete(self, request, pk):
        folder = get_folder_or_404(pk, request.user)
        Bookmark.objects.filter(folder=folder).update(folder=None)  # keep the saved posts
        folder.delete()
        return Response(status=204)
