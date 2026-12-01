from safety.models import Block, Mute

from .models import Follow, Profile


def privacy_dict(profile):
    return {
        "ai_enabled": profile.ai_enabled,
        "discoverable": profile.discoverable,
        "is_private": profile.is_private,
        "share_location": profile.share_location,
        "location": profile.location,
        "totp_enabled": profile.totp_enabled,
        "has_password": profile.user.has_usable_password(),
        "google_linked": bool(profile.google_sub),
    }


def user_dict(user, viewer=None):
    profile, _ = Profile.objects.get_or_create(user=user)
    follow_status = None  # None, "pending", or "accepted"
    if viewer is not None and viewer.is_authenticated and viewer.pk != user.pk:
        link = Follow.objects.filter(follower=viewer, following=user).first()
        follow_status = link.status if link else None
    is_following = follow_status == "accepted"
    data = {
        "id": str(user.pk),
        "username": user.username,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "display_name": f"{user.first_name} {user.last_name}".strip() or user.username,
        "bio": profile.bio,
        "avatar_url": profile.avatar_url,
        "banner_url": profile.banner_url,
        "followers_count": profile.followers_count,
        "following_count": profile.following_count,
        "is_following": is_following,
        "follow_status": follow_status,
        "is_private": profile.is_private,
        "is_me": viewer is not None and viewer.is_authenticated and viewer.pk == user.pk,
        "joined": user.date_joined.isoformat(),
    }
    if viewer is not None and viewer.is_authenticated and viewer.pk != user.pk:
        data["is_blocked"] = Block.objects.filter(blocker=viewer, blocked=user).exists()
        data["is_muted"] = Mute.objects.filter(user=viewer, muted=user).exists()
    if data["is_me"]:
        data["settings"] = privacy_dict(profile)
        data["is_staff"] = user.is_staff
    return data
