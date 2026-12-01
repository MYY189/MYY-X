import re
from datetime import datetime

from django.contrib.auth import get_user_model
from django.utils import timezone

from accounts.models import Profile

from .models import Bookmark, Like, PollVote, Post

User = get_user_model()
TAG_RE = re.compile(r"#(\w{1,50})")
MENTION_RE = re.compile(r"@(\w{3,20})")


def extract_hashtags(text):
    return list(dict.fromkeys(t.lower() for t in TAG_RE.findall(text)))


def tag_index(hashtags):
    return f" {' '.join(hashtags)} " if hashtags else ""


def extract_mentions(text):
    names = list(dict.fromkeys(m.lower() for m in MENTION_RE.findall(text)))
    return [u.username for n in names for u in User.objects.filter(username__iexact=n)[:1]]


class PostContext:
    """Looks up, in a few queries for a whole page, what the viewer has liked,
    bookmarked, and voted on, so a feed page never does one query per post."""

    def __init__(self, posts, user):
        ids = [p.pk for p in posts]
        self.user_id = user.pk
        self.liked = set()
        self.bookmarked = set()
        self.votes = {}
        self.reposted = set()
        self.avatars = {}
        self.names = {}
        self.originals = {}  # reposts and quotes show a summary of the original post
        if not ids:
            return
        self.avatars = dict(
            Profile.objects.filter(user_id__in={p.author_id for p in posts}).values_list("user_id", "avatar_url")
        )
        self.names = {
            pk: f"{first} {last}".strip()
            for pk, first, last in User.objects.filter(pk__in={p.author_id for p in posts}).values_list("pk", "first_name", "last_name")
        }
        self.liked = set(Like.objects.filter(user=user, post_id__in=ids).values_list("post_id", flat=True))
        self.bookmarked = set(
            Bookmark.objects.filter(user=user, post_id__in=ids).values_list("post_id", flat=True)
        )
        self.reposted = set(
            Post.objects.filter(author=user, repost_of_id__in=ids, text="").values_list("repost_of_id", flat=True)
        )
        original_ids = [p.repost_of_id for p in posts if p.repost_of_id]
        if original_ids:
            self.originals = {o.pk: o for o in Post.objects.filter(pk__in=original_ids)}
        poll_ids = [p.pk for p in posts if p.poll]
        if poll_ids:
            rows = PollVote.objects.filter(post_id__in=poll_ids).values_list("post_id", "user_id", "option")
            for post_id, uid, option in rows:
                self.votes.setdefault(post_id, []).append((uid, option))


def poll_dict(post, ctx):
    poll = post.poll
    if not poll:
        return None
    options = poll["options"]
    counts = [0] * len(options)
    mine = None
    for uid, option in ctx.votes.get(post.pk, []):
        if 0 <= option < len(counts):
            counts[option] += 1
        if uid == ctx.user_id:
            mine = option
    ends_at = datetime.fromisoformat(poll["ends_at"])
    ended = ends_at < timezone.now()
    correct = poll.get("correct")
    reveal = mine is not None or ended
    return {
        "options": [{"text": t, "votes": counts[i]} for i, t in enumerate(options)],
        "total": sum(counts),
        "my_vote": mine,
        "ended": ended,
        "ends_at": poll["ends_at"],
        "is_quiz": correct is not None,
        "correct": correct if (correct is not None and reveal) else None,
    }


def original_summary(post, ctx):
    original = ctx.originals.get(post.repost_of_id) if post.repost_of_id else None
    if original is None:
        return None
    return {
        "id": str(original.pk),
        "author": {"id": str(original.author_id), "username": original.author_username},
        "text": original.text,
        "media_urls": original.media_urls,
        "created_at": original.created_at.isoformat(),
    }


def post_dict(post, ctx):
    return {
        "id": str(post.pk),
        "author": {
            "id": str(post.author_id),
            "username": post.author_username,
            "display_name": ctx.names.get(post.author_id) or post.author_username,
            "avatar_url": ctx.avatars.get(post.author_id, ""),
        },
        "text": post.text,
        "media_urls": post.media_urls,
        "hashtags": post.hashtags,
        "mentions": post.mentions,
        "poll": poll_dict(post, ctx),
        "location": post.location,
        "parent_id": str(post.parent_id) if post.parent_id else None,
        "repost_of": str(post.repost_of_id) if post.repost_of_id else None,
        "original": original_summary(post, ctx),
        "is_repost": bool(post.repost_of_id and not post.text),
        "visibility": post.visibility,
        "content_warning": post.content_warning,
        "edited_at": post.edited_at.isoformat() if post.edited_at else None,
        "edit_count": len(post.edit_history or []),
        "like_count": post.like_count,
        "reply_count": post.reply_count,
        "repost_count": post.repost_count,
        "liked_by_me": post.pk in ctx.liked,
        "bookmarked_by_me": post.pk in ctx.bookmarked,
        "reposted_by_me": post.pk in ctx.reposted,
        "created_at": post.created_at.isoformat(),
    }


def single(post, user):
    return post_dict(post, PostContext([post], user))
