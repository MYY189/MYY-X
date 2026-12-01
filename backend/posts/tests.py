from datetime import timedelta

from django.utils import timezone

from accounts.models import Follow
from accounts.testing import MYYTestCase, make_user

from .models import Post


def post(client, text, **extra):
    return client.post("/api/posts/", {"text": text, **extra}, format="json")


class PostTests(MYYTestCase):
    def setUp(self):
        super().setUp()
        self.alice, self.bob = make_user("alice"), make_user("bob")
        self.a, self.b = self.client_for(self.alice), self.client_for(self.bob)

    def test_create_and_limits(self):
        self.assertEqual(post(self.a, "Hello #world @bob").status_code, 201)
        self.assertEqual(post(self.a, "").status_code, 400)
        self.assertEqual(post(self.a, "x" * 281).status_code, 400)
        created = Post.objects.get(author=self.alice)
        self.assertEqual(created.hashtags, ["world"])
        self.assertEqual(created.mentions, ["bob"])

    def test_feed_shows_followed_posts_only(self):
        post(self.b, "from bob")
        self.assertEqual(len(self.a.get("/api/feed/").data["results"]), 0)
        Follow.objects.create(follower=self.alice, following=self.bob, status="accepted")
        self.assertEqual(len(self.a.get("/api/feed/").data["results"]), 1)

    def test_like_toggle(self):
        pid = post(self.a, "like me").data["id"]
        first = self.b.post(f"/api/posts/{pid}/like/").data
        self.assertTrue(first["liked"])
        self.assertEqual(first["like_count"], 1)
        self.assertEqual(self.b.post(f"/api/posts/{pid}/like/").data["like_count"], 0)

    def test_reply_and_notification(self):
        pid = post(self.a, "question?").data["id"]
        self.assertEqual(post(self.b, "answer", parent_id=pid).status_code, 201)
        self.assertEqual(self.a.get("/api/notifications/unread-count/").data["count"], 1)

    def test_poll_vote_once(self):
        poll = {"options": ["A", "B"], "duration_hours": 1}
        pid = post(self.a, "pick", poll=poll).data["id"]
        self.assertEqual(self.b.post(f"/api/posts/{pid}/vote/", {"option": 1}, format="json").status_code, 200)
        self.assertEqual(self.b.post(f"/api/posts/{pid}/vote/", {"option": 0}, format="json").status_code, 400)
        self.assertEqual(self.b.get(f"/api/posts/{pid}/").data["poll"]["my_vote"], 1)

    def test_quiz_hides_answer_until_voted(self):
        poll = {"options": ["A", "B"], "duration_hours": 1, "correct": 0}
        pid = post(self.a, "quiz", poll=poll).data["id"]
        self.assertIsNone(self.b.get(f"/api/posts/{pid}/").data["poll"]["correct"])
        self.b.post(f"/api/posts/{pid}/vote/", {"option": 1}, format="json")
        self.assertEqual(self.b.get(f"/api/posts/{pid}/").data["poll"]["correct"], 0)

    def test_edit_window_and_history(self):
        pid = post(self.a, "first draft").data["id"]
        res = self.a.patch(f"/api/posts/{pid}/", {"text": "second draft"}, format="json")
        self.assertEqual(res.data["edit_count"], 1)
        self.assertEqual(self.a.get(f"/api/posts/{pid}/history/").data["versions"][0]["text"], "first draft")
        self.assertEqual(self.b.patch(f"/api/posts/{pid}/", {"text": "hack"}, format="json").status_code, 403)
        Post.objects.filter(pk=pid).update(created_at=timezone.now() - timedelta(minutes=31))
        self.assertEqual(self.a.patch(f"/api/posts/{pid}/", {"text": "too late"}, format="json").status_code, 400)

    def test_followers_only_post_is_hidden_from_strangers(self):
        pid = post(self.a, "just for followers", visibility="followers").data["id"]
        self.assertEqual(self.b.get(f"/api/posts/{pid}/").status_code, 404)
        Follow.objects.create(follower=self.bob, following=self.alice, status="accepted")
        self.assertEqual(self.b.get(f"/api/posts/{pid}/").status_code, 200)

    def test_repost_toggle_counts(self):
        pid = post(self.a, "worth sharing").data["id"]
        self.assertTrue(self.b.post(f"/api/posts/{pid}/repost/").data["reposted"])
        self.assertEqual(self.a.get(f"/api/posts/{pid}/").data["repost_count"], 1)
        self.assertFalse(self.b.post(f"/api/posts/{pid}/repost/").data["reposted"])

    def test_bookmark_folders(self):
        pid = post(self.a, "save this").data["id"]
        folder = self.b.post("/api/bookmark-folders/", {"name": "Later"}, format="json").data["id"]
        self.assertTrue(self.b.post(f"/api/posts/{pid}/bookmark/", {"folder_id": folder}, format="json").data["bookmarked"])
        self.assertEqual(len(self.b.get(f"/api/bookmarks/?folder={folder}").data["results"]), 1)

    def test_hashtag_and_trending(self):
        post(self.a, "learning #django today")
        self.assertEqual(len(self.b.get("/api/hashtags/django/").data["results"]), 1)
        self.assertEqual(self.b.get("/api/trending/").data[0]["tag"], "django")

    def test_first_post_milestone_notification(self):
        post(self.a, "my first post")
        kinds = [n["type"] for n in self.a.get("/api/notifications/").data["results"]]
        self.assertIn("milestone", kinds)

    def test_streak_and_badges(self):
        post(self.a, "day one")
        data = self.b.get("/api/users/alice/progress/").data
        self.assertEqual(data["streak"]["current"], 1)
        self.assertTrue(next(b for b in data["badges"] if b["id"] == "first_post")["earned"])

    def test_hashtag_suggestions(self):
        post(self.a, "loving #django and #docker")
        tags = [t["tag"] for t in self.b.get("/api/hashtags/suggest/?q=d").data]
        self.assertIn("django", tags)

    def test_posts_carry_the_authors_display_name(self):
        pid = post(self.a, "hello").data["id"]
        self.assertEqual(self.b.get(f"/api/posts/{pid}/").data["author"]["display_name"], "Alice Tester")

    def test_polls_feed_and_profile_polls_tab(self):
        poll = {"options": ["Yes", "No"], "duration_hours": 1}
        post(self.a, "plain post")
        post(self.a, "vote please", poll=poll)
        everyone = self.b.get("/api/feed/polls/").data["results"]
        self.assertEqual(len(everyone), 1)
        self.assertIsNotNone(everyone[0]["poll"])
        mine = self.b.get("/api/posts/?author=alice&polls=1").data["results"]
        self.assertEqual(len(mine), 1)
        self.assertEqual(len(self.b.get("/api/posts/?author=alice").data["results"]), 2)

    def test_poll_options_are_saved_exactly_and_in_order(self):
        poll = {"options": ["  Tabs ", "Spaces", "", "Both"], "duration_hours": 24, "correct": 2}
        res = post(self.a, "choose", poll=poll)
        self.assertEqual(res.status_code, 201)
        shown = [o["text"] for o in res.data["poll"]["options"]]
        self.assertEqual(shown, ["Tabs", "Spaces", "Both"])  # blanks dropped, text trimmed, order kept
        fetched = [o["text"] for o in self.b.get(f"/api/posts/{res.data['id']}/").data["poll"]["options"]]
        self.assertEqual(fetched, shown)

    def test_duplicate_poll_options_are_refused(self):
        poll = {"options": ["Same", "same"], "duration_hours": 1}
        self.assertEqual(post(self.a, "dup", poll=poll).status_code, 400)

    def test_polls_tab_only_lists_polls(self):
        post(self.a, "just text")
        self.assertEqual(len(self.b.get("/api/feed/polls/").data["results"]), 0)
