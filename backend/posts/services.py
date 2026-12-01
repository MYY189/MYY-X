from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db.models import F
from django.utils import timezone

from accounts.models import Profile
from notifications.models import Notification
from notifications.utils import notify, notify_self

from .models import Post
from .serializers import extract_hashtags, extract_mentions, tag_index

User = get_user_model()
MILESTONES = {1: "You published your first post", 10: "You reached 10 posts", 100: "You reached 100 posts"}


def clean_poll(raw):
    """Returns (poll or None, error message or None)."""
    if not raw:
        return None, None
    if not isinstance(raw, dict):
        return None, "That poll isn't valid."
    options = [str(o).strip() for o in raw.get("options", []) if str(o).strip()]
    if not 2 <= len(options) <= 4 or any(len(o) > 40 for o in options):
        return None, "A poll needs 2 to 4 options of up to 40 characters each."
    if len({o.lower() for o in options}) != len(options):
        return None, "Each poll option must be different."
    try:
        hours = int(raw.get("duration_hours", 24))
    except (TypeError, ValueError):
        return None, "Choose how long the poll runs."
    if not 1 <= hours <= 168:
        return None, "A poll can run from 1 hour to 7 days."
    correct = raw.get("correct")
    if correct is not None and (not isinstance(correct, int) or isinstance(correct, bool) or not 0 <= correct < len(options)):
        return None, "Pick which option is the correct answer."
    return {
        "options": options,
        "ends_at": (timezone.now() + timedelta(hours=hours)).isoformat(),
        "correct": correct,
    }, None


def create_post(author, text, media=None, parent=None, poll=None, repost_of=None, visibility="public", content_warning=""):
    """The one place posts are made, so scheduled posts behave like normal ones."""
    profile = Profile.objects.filter(user=author).first()
    location = profile.location.lower() if profile and profile.share_location and profile.location else ""
    hashtags = extract_hashtags(text)
    if profile and profile.is_private:
        visibility = "followers"  # a private account never posts publicly
    post = Post.objects.create(
        author=author,
        author_username=author.username,
        text=text,
        media_urls=media or [],
        hashtags=hashtags,
        tag_index=tag_index(hashtags),
        mentions=extract_mentions(text),
        visibility=visibility,
        content_warning=content_warning,
        repost_of=repost_of,
        poll=poll,
        location=location,
        parent=parent,
    )
    if parent:
        Post.objects.filter(pk=parent.pk).update(reply_count=F("reply_count") + 1)
        notify(parent.author, author, Notification.REPLY, post)
    for mentioned in User.objects.filter(username__in=post.mentions):
        if not parent or mentioned.pk != parent.author_id:
            notify(mentioned, author, Notification.MENTION, post)
    if repost_of:
        Post.objects.filter(pk=repost_of.pk).update(repost_count=F("repost_count") + 1)
        notify(repost_of.author, author, "repost" if not text else "quote", post)
    if not parent and not repost_of:
        total = Post.objects.filter(author=author, parent=None).count()
        if total in MILESTONES:
            notify_self(author, "milestone", MILESTONES[total])
    return post
