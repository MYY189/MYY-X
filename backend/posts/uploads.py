import uuid

from django.conf import settings
from django.core.files.storage import default_storage
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

IMAGE_MAX = 5 * 1024 * 1024
MEDIA_MAX = 25 * 1024 * 1024  # short recorded clips


def sniff(head):
    """Identify the file from its first bytes (never trust the filename).
    Returns (extension, is_image) or None."""
    if head.startswith(b"\xff\xd8\xff"):
        return "jpg", True
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png", True
    if head[:6] in (b"GIF87a", b"GIF89a"):
        return "gif", True
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "webp", True
    if head[:4] == b"\x1a\x45\xdf\xa3":
        return "webm", False
    if head[4:8] == b"ftyp":
        return "mp4", False
    if head[:4] == b"OggS":
        return "ogg", False
    if head[:3] == b"ID3" or (len(head) > 1 and head[0] == 0xFF and head[1] & 0xE0 == 0xE0):
        return "mp3", False
    if head[:4] == b"RIFF" and head[8:12] == b"WAVE":
        return "wav", False
    return None


class MediaUploadView(APIView):
    """Images, and short audio or video clips. Posts show clips from the /audio/ folder
    in an audio player and everything else video-shaped in a video player."""

    parser_classes = [MultiPartParser]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "upload"

    def post(self, request):
        file = request.FILES.get("file")
        if file is None:
            return Response({"detail": "Choose a file to upload."}, status=400)
        found = sniff(file.read(16))
        file.seek(0)
        if found is None:
            return Response({"detail": "Use a JPG, PNG, GIF, WebP image, or an audio or video clip."}, status=400)
        ext, is_image = found
        if file.size > (IMAGE_MAX if is_image else MEDIA_MAX):
            return Response({"detail": "Images can be up to 5 MB and clips up to 25 MB."}, status=400)

        folder = "audio/" if request.data.get("kind") == "audio" and not is_image else ""
        name = default_storage.save(f"uploads/{request.user.pk}/{folder}{uuid.uuid4().hex}.{ext}", file)
        return Response({"url": default_storage.url(name)}, status=201)


def valid_media_urls(value):
    """Only accept files we hosted ourselves, at most four."""
    return (
        isinstance(value, list)
        and len(value) <= 4
        and all(isinstance(u, str) and u.startswith(settings.MEDIA_URL) and ".." not in u for u in value)
    )
