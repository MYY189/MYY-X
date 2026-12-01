from .models import Block, Mute, MutedWord


def blocked_ids(user):
    """People who are blocked by you or who blocked you. Neither side sees the other."""
    ids = set(Block.objects.filter(blocker=user).values_list("blocked_id", flat=True))
    ids |= set(Block.objects.filter(blocked=user).values_list("blocker_id", flat=True))
    return ids


def is_blocked_between(a, b):
    return (
        Block.objects.filter(blocker=a, blocked=b).exists()
        or Block.objects.filter(blocker=b, blocked=a).exists()
    )


def filter_posts(queryset, user, mutes=True):
    """Hide posts from blocked people. With mutes=True (feeds, search) also hide muted people
    and posts containing muted words. Profile pages use mutes=False so you can still visit
    someone you muted."""
    hidden = blocked_ids(user)
    if mutes:
        hidden |= set(Mute.objects.filter(user=user).values_list("muted_id", flat=True))
    if hidden:
        queryset = queryset.exclude(author_id__in=list(hidden))
    if mutes:
        for word in MutedWord.objects.filter(user=user).values_list("word", flat=True)[:30]:
            queryset = queryset.exclude(text__icontains=word)
    return queryset
