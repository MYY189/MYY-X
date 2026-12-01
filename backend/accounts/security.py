import re

from django.contrib.auth import get_user_model
from django.http import Http404, JsonResponse
from rest_framework.response import Response
from rest_framework.views import APIView

from . import totp
from .devices import device_hash
from .models import Device, Follow, Profile
from .serializers import privacy_dict

User = get_user_model()


def confirmed(request):
    """Password check for sensitive actions. Google-only accounts have no password, so
    they confirm by typing their username instead."""
    user = request.user
    given = str(request.data.get("password", ""))
    if user.has_usable_password():
        return user.check_password(given)
    return given.strip().lower() == user.username.lower()


def profile_of(user):
    return Profile.objects.get_or_create(user=user)[0]


# ---------- Devices ----------
class DeviceListView(APIView):
    def get(self, request):
        current = device_hash(request)
        items = Device.objects.filter(user=request.user).order_by("-last_seen")
        return Response(
            [
                {
                    "id": str(d.pk),
                    "label": d.label,
                    "ip": d.ip,
                    "first_seen": d.first_seen.isoformat(),
                    "last_seen": d.last_seen.isoformat(),
                    "current": d.device_hash == current,
                }
                for d in items
            ]
        )


class DeviceDetailView(APIView):
    def delete(self, request, pk):
        deleted = False
        try:
            device = Device.objects.get(pk=pk, user=request.user)
            device.delete()
            deleted = True
        except Exception:
            pass
        if not deleted:
            raise Http404
        return Response(status=204)


# ---------- Authenticator app ----------
class TotpSetupView(APIView):
    def post(self, request):
        profile = profile_of(request.user)
        if profile.totp_enabled:
            return Response({"detail": "Authenticator login is already on."}, status=400)
        profile.totp_secret = totp.new_secret()
        profile.save()
        return Response(
            {"secret": profile.totp_secret, "uri": totp.provisioning_uri(profile.totp_secret, request.user.username)}
        )


class TotpEnableView(APIView):
    def post(self, request):
        profile = profile_of(request.user)
        code = re.sub(r"\D", "", str(request.data.get("code", "")))
        if not profile.totp_secret:
            return Response({"detail": "Start setup first."}, status=400)
        if not totp.verify(profile.totp_secret, code):
            return Response({"detail": "That code didn't match. Check your app and try again."}, status=400)
        profile.totp_enabled = True
        profile.save()
        return Response(privacy_dict(profile))


class TotpDisableView(APIView):
    def post(self, request):
        if not confirmed(request):
            return Response({"detail": "That confirmation is incorrect."}, status=400)
        profile = profile_of(request.user)
        profile.totp_enabled = False
        profile.totp_secret = ""
        profile.save()
        return Response(privacy_dict(profile))


# ---------- Privacy dashboard ----------
class PrivacyView(APIView):
    def get(self, request):
        return Response(privacy_dict(profile_of(request.user)))

    def patch(self, request):
        profile = profile_of(request.user)
        was_private = profile.is_private
        for field in ("ai_enabled", "discoverable", "share_location", "is_private"):
            if field in request.data:
                if not isinstance(request.data[field], bool):
                    return Response({"detail": f"{field} must be true or false."}, status=400)
                setattr(profile, field, request.data[field])
        if "location" in request.data:
            location = str(request.data["location"]).strip()
            if len(location) > 60:
                return Response({"detail": "Keep your city under 60 characters."}, status=400)
            profile.location = location
        if profile.share_location and not profile.location:
            return Response({"detail": "Add your city to use the local feed."}, status=400)
        profile.save()
        if profile.is_private and not was_private:
            # Existing public posts become followers-only. Turning privacy off later does not
            # make old posts public again; that is the safer default.
            from posts.models import Post

            Post.objects.filter(author=request.user, visibility="public").update(visibility="followers")
        return Response(privacy_dict(profile))


class ExportView(APIView):
    """Download everything we hold about you as a JSON file."""

    def get(self, request):
        from posts.models import Bookmark, Like, Post

        user = request.user
        profile = profile_of(user)
        data = {
            "account": {
                "username": user.username,
                "first_name": user.first_name,
                "last_name": user.last_name,
                "email": user.email,
                "joined": user.date_joined.isoformat(),
                "bio": profile.bio,
                "location": profile.location,
                "settings": privacy_dict(profile),
            },
            "posts": [
                {"id": str(p.pk), "text": p.text, "media": p.media_urls, "created_at": p.created_at.isoformat()}
                for p in Post.objects.filter(author=user)
            ],
            "likes": [str(pid) for pid in Like.objects.filter(user=user).values_list("post_id", flat=True)],
            "bookmarks": [str(pid) for pid in Bookmark.objects.filter(user=user).values_list("post_id", flat=True)],
            "following": [
                User.objects.get(pk=uid).username
                for uid in Follow.objects.filter(follower=user, status="accepted").values_list("following_id", flat=True)
            ],
            "devices": [
                {"label": d.label, "last_seen": d.last_seen.isoformat()} for d in Device.objects.filter(user=user)
            ],
        }
        response = JsonResponse(data, json_dumps_params={"indent": 2})
        response["Content-Disposition"] = 'attachment; filename="myy-data.json"'
        return response


class DeleteAccountView(APIView):
    def post(self, request):
        if not confirmed(request):
            return Response({"detail": "That confirmation is incorrect."}, status=400)
        request.user.delete()
        return Response(status=204)
