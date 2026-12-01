from datetime import timedelta

from django.utils import timezone

from accounts.testing import MYYTestCase, make_user


class EventTests(MYYTestCase):
    def setUp(self):
        super().setUp()
        self.alice, self.bob = make_user("alice"), make_user("bob")
        self.a, self.b = self.client_for(self.alice), self.client_for(self.bob)

    def create(self, hours=48):
        when = (timezone.now() + timedelta(hours=hours)).isoformat()
        return self.a.post("/api/events/", {"title": "Meetup", "starts_at": when}, format="json")

    def test_create_rsvp_and_counts(self):
        eid = self.create().data["id"]
        res = self.b.post(f"/api/events/{eid}/rsvp/", {"status": "going"}, format="json")
        self.assertEqual(res.data["going"], 2)  # the host counts as going
        self.assertEqual(res.data["my_rsvp"], "going")

    def test_past_events_are_refused(self):
        past = (timezone.now() - timedelta(hours=1)).isoformat()
        res = self.a.post("/api/events/", {"title": "Old", "starts_at": past}, format="json")
        self.assertEqual(res.status_code, 400)

    def test_reminder_arrives_within_the_hour(self):
        eid = self.create(hours=1).data["id"]  # starts in about an hour
        self.b.post(f"/api/events/{eid}/rsvp/", {"status": "going"}, format="json")
        count = self.b.get("/api/notifications/unread-count/").data["count"]
        self.assertEqual(count, 1)

    def test_only_host_can_cancel(self):
        eid = self.create().data["id"]
        self.assertEqual(self.b.delete(f"/api/events/{eid}/").status_code, 403)
        self.assertEqual(self.a.delete(f"/api/events/{eid}/").status_code, 204)
