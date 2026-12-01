from datetime import timedelta

from django.utils import timezone

from accounts.testing import MYYTestCase, make_user
from posts.models import Post

from .models import ScheduledPost
from .services import publish_due


class ContentTests(MYYTestCase):
    def setUp(self):
        super().setUp()
        self.alice = make_user("alice")
        self.a = self.client_for(self.alice)

    def test_story_expires_after_24_hours(self):
        self.a.post("/api/stories/", {"text": "hi"}, format="json")
        self.assertEqual(len(self.a.get("/api/stories/").data), 1)
        from .models import Story

        Story.objects.update(expires_at=timezone.now() - timedelta(minutes=1))
        self.assertEqual(len(self.a.get("/api/stories/").data), 0)

    def test_article_validation(self):
        bad = self.a.post("/api/articles/", {"title": "x", "body": "short"}, format="json")
        self.assertEqual(bad.status_code, 400)
        ok = self.a.post("/api/articles/", {"title": "Hello", "body": "A long enough body for an article."}, format="json")
        self.assertEqual(ok.status_code, 201)

    def test_daily_series_publishes_and_reschedules(self):
        item = ScheduledPost.objects.create(
            author=self.alice, text="Tip of the day", publish_at=timezone.now() - timedelta(minutes=5), repeat="daily"
        )
        self.assertEqual(publish_due(), 1)
        self.assertEqual(Post.objects.filter(author=self.alice).count(), 1)
        item.refresh_from_db()
        self.assertTrue(item.active)
        self.assertGreater(item.publish_at, timezone.now())
        self.assertEqual(publish_due(), 0)

    def test_one_off_schedule_deactivates(self):
        item = ScheduledPost.objects.create(
            author=self.alice, text="Once", publish_at=timezone.now() - timedelta(minutes=1), repeat="none"
        )
        publish_due()
        item.refresh_from_db()
        self.assertFalse(item.active)

    def test_cannot_schedule_in_the_past(self):
        past = (timezone.now() - timedelta(hours=1)).isoformat()
        res = self.a.post("/api/scheduled/", {"text": "late", "publish_at": past}, format="json")
        self.assertEqual(res.status_code, 400)
