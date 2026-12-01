from accounts.models import Follow
from accounts.testing import MYYTestCase, make_user
from posts.models import Post


class SafetyTests(MYYTestCase):
    def setUp(self):
        super().setUp()
        self.alice, self.bob = make_user("alice"), make_user("bob")
        self.staff = make_user("mod")
        self.staff.is_staff = True
        self.staff.save()
        self.a, self.b, self.s = self.client_for(self.alice), self.client_for(self.bob), self.client_for(self.staff)

    def test_block_hides_posts_and_removes_follows(self):
        Follow.objects.create(follower=self.alice, following=self.bob, status="accepted")
        self.b.post("/api/posts/", {"text": "hello"}, format="json")
        self.assertEqual(len(self.a.get("/api/feed/").data["results"]), 1)
        self.assertTrue(self.a.post("/api/safety/block/bob/").data["blocked"])
        self.assertEqual(len(self.a.get("/api/feed/").data["results"]), 0)
        self.assertFalse(Follow.objects.filter(follower=self.alice).exists())
        self.assertEqual(self.a.post("/api/users/bob/follow/").status_code, 403)

    def test_mute_and_muted_words(self):
        Follow.objects.create(follower=self.alice, following=self.bob, status="accepted")
        self.b.post("/api/posts/", {"text": "spoilers ahead"}, format="json")
        self.a.post("/api/safety/muted-words/", {"word": "spoilers"}, format="json")
        self.assertEqual(len(self.a.get("/api/feed/").data["results"]), 0)

    def test_report_and_staff_resolution(self):
        pid = self.b.post("/api/posts/", {"text": "buy now!!!"}, format="json").data["id"]
        self.assertEqual(self.a.post("/api/reports/", {"post_id": pid, "reason": "spam"}, format="json").status_code, 201)
        self.assertEqual(self.a.get("/api/admin-api/reports/").status_code, 403)  # not staff
        reports = self.s.get("/api/admin-api/reports/").data["results"]
        self.assertEqual(len(reports), 1)
        done = self.s.post(f"/api/admin-api/reports/{reports[0]['id']}/resolve/", {"action": "remove_post"}, format="json")
        self.assertEqual(done.data["status"], "resolved")
        self.assertFalse(Post.objects.filter(author=self.bob).exists())

    def test_cannot_report_yourself(self):
        pid = self.a.post("/api/posts/", {"text": "mine"}, format="json").data["id"]
        self.assertEqual(self.a.post("/api/reports/", {"post_id": pid, "reason": "spam"}, format="json").status_code, 400)

    def test_stats_are_staff_only(self):
        self.assertEqual(self.a.get("/api/admin-api/stats/").status_code, 403)
        self.assertEqual(self.s.get("/api/admin-api/stats/").status_code, 200)
