from django.db.models import Q

from accounts.models import Follow


def following_ids(user):
    return list(Follow.objects.filter(follower=user, status="accepted").values_list("following_id", flat=True))


def visible_q(user):
    """Public posts, plus followers-only posts from you and from people you follow."""
    return Q(visibility="public") | Q(author_id__in=following_ids(user) + [user.pk])


def can_see(post, user):
    if post.visibility == "public" or post.author_id == user.pk:
        return True
    return Follow.objects.filter(follower=user, following_id=post.author_id, status="accepted").exists()
