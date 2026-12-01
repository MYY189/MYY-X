from accounts.testing import MYYTestCase, make_user


class ChatTests(MYYTestCase):
    def setUp(self):
        super().setUp()
        self.alice, self.bob, self.cara = make_user("alice"), make_user("bob"), make_user("cara")
        self.a, self.b, self.c = self.client_for(self.alice), self.client_for(self.bob), self.client_for(self.cara)

    def start(self):
        return self.a.post("/api/conversations/", {"username": "bob"}, format="json").data["id"]

    def test_one_conversation_per_pair(self):
        first = self.start()
        again = self.b.post("/api/conversations/", {"username": "alice"}, format="json").data["id"]
        self.assertEqual(first, again)

    def test_send_unread_and_read(self):
        cid = self.start()
        self.assertEqual(self.a.post(f"/api/conversations/{cid}/messages/", {"text": "hi bob"}, format="json").status_code, 201)
        self.assertEqual(self.b.get("/api/chat/unread-count/").data["count"], 1)
        self.b.post(f"/api/conversations/{cid}/read/")
        self.assertEqual(self.b.get("/api/chat/unread-count/").data["count"], 0)
        self.assertEqual(len(self.b.get(f"/api/conversations/{cid}/messages/").data["results"]), 1)

    def test_outsiders_cannot_read_or_send(self):
        cid = self.start()
        self.assertEqual(self.c.get(f"/api/conversations/{cid}/messages/").status_code, 404)
        self.assertEqual(self.c.post(f"/api/conversations/{cid}/messages/", {"text": "hi"}, format="json").status_code, 404)

    def test_blocked_users_cannot_message(self):
        cid = self.start()
        self.b.post("/api/safety/block/alice/")
        res = self.a.post(f"/api/conversations/{cid}/messages/", {"text": "hello?"}, format="json")
        self.assertEqual(res.status_code, 403)

    def test_only_sender_can_delete(self):
        cid = self.start()
        mid = self.a.post(f"/api/conversations/{cid}/messages/", {"text": "oops"}, format="json").data["id"]
        self.assertEqual(self.b.delete(f"/api/conversations/{cid}/messages/{mid}/").status_code, 404)
        self.assertEqual(self.a.delete(f"/api/conversations/{cid}/messages/{mid}/").status_code, 204)
