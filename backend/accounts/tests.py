import re
from unittest import mock

from django.core import mail
from rest_framework.test import APIClient

from .models import Profile
from .testing import MYYTestCase, User, make_user
from .views import tokens_for

CAPTCHA = "accounts.views.verify_turnstile"


def emailed_code():
    return re.search(r"\b(\d{6})\b", mail.outbox[-1].body).group(1)


class SignInFlowTests(MYYTestCase):
    def test_sign_up_needs_code_then_captcha_before_tokens(self):
        client = APIClient()
        res = client.post(
            "/api/auth/register/",
            {"username": "dana", "first_name": "Dana", "last_name": "Scully", "email": "dana@example.com", "password": "a-Strong-pass-77"},
            format="json",
        )
        self.assertEqual(res.status_code, 201)
        self.assertNotIn("access", res.data)
        key = res.data["challenge"]

        # CAPTCHA before the code is refused
        with mock.patch(CAPTCHA, return_value=True):
            early = client.post("/api/auth/captcha/", {"challenge": key, "token": "x"}, format="json")
        self.assertEqual(early.status_code, 400)

        wrong = client.post("/api/auth/otp/verify/", {"challenge": key, "code": "000000"}, format="json")
        self.assertIn(wrong.status_code, (400, 429))

        ok = client.post("/api/auth/otp/verify/", {"challenge": key, "code": emailed_code()}, format="json")
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok.data["stage"], "captcha")

        with mock.patch(CAPTCHA, return_value=False):
            bad = client.post("/api/auth/captcha/", {"challenge": key, "token": "x"}, format="json")
        self.assertEqual(bad.status_code, 400)

        with mock.patch(CAPTCHA, return_value=True):
            done = client.post("/api/auth/captcha/", {"challenge": key, "token": "x"}, format="json")
        self.assertEqual(done.status_code, 200)
        self.assertIn("access", done.data)

        client.credentials(HTTP_AUTHORIZATION=f"Bearer {done.data['access']}")
        me = client.get("/api/auth/me/").data
        self.assertEqual(me["username"], "dana")
        self.assertEqual(me["display_name"], "Dana Scully")

    def test_wrong_password_is_rejected(self):
        make_user("erin")
        res = APIClient().post("/api/auth/login/", {"username": "erin", "password": "nope"}, format="json")
        self.assertEqual(res.status_code, 401)

    def test_five_wrong_codes_lock_the_challenge(self):
        make_user("frank")
        client = APIClient()
        key = client.post("/api/auth/login/", {"username": "frank", "password": "test-pass-12345"}, format="json").data["challenge"]
        statuses = [
            client.post("/api/auth/otp/verify/", {"challenge": key, "code": "111111"}, format="json").status_code
            for _ in range(5)
        ]
        self.assertEqual(statuses[-1], 429)

    def test_password_only_login_endpoint_issues_no_tokens(self):
        make_user("gina")
        res = APIClient().post("/api/auth/login/", {"username": "gina", "password": "test-pass-12345"}, format="json")
        self.assertNotIn("access", res.data)


class SessionTests(MYYTestCase):
    def test_logout_all_revokes_existing_tokens(self):
        user = make_user("hank")
        tokens = tokens_for(user)
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
        self.assertEqual(client.get("/api/auth/me/").status_code, 200)
        self.assertEqual(client.post("/api/auth/logout-all/").status_code, 204)
        self.assertEqual(client.get("/api/auth/me/").status_code, 401)
        refresh = APIClient().post("/api/auth/refresh/", {"refresh": tokens["refresh"]}, format="json")
        self.assertEqual(refresh.status_code, 401)

    def test_refresh_gives_new_access_token(self):
        user = make_user("iris")
        res = APIClient().post("/api/auth/refresh/", {"refresh": tokens_for(user)["refresh"]}, format="json")
        self.assertEqual(res.status_code, 200)
        self.assertIn("access", res.data)


class FollowTests(MYYTestCase):
    def test_follow_toggle_updates_counts(self):
        a, b = make_user("ann"), make_user("ben")
        client = self.client_for(a)
        self.assertTrue(client.post("/api/users/ben/follow/").data["is_following"])
        self.assertEqual(Profile.objects.get(user=b).followers_count, 1)
        self.assertFalse(client.post("/api/users/ben/follow/").data["is_following"])
        self.assertEqual(Profile.objects.get(user=b).followers_count, 0)

    def test_private_account_needs_approval(self):
        a, b = make_user("cat"), make_user("dan", is_private=True)
        res = self.client_for(a).post("/api/users/dan/follow/")
        self.assertEqual(res.data["follow_status"], "pending")
        self.assertEqual(Profile.objects.get(user=b).followers_count, 0)
        self.assertEqual(len(self.client_for(b).get("/api/follow-requests/").data), 1)
        self.client_for(b).post("/api/follow-requests/cat/accept/")
        self.assertEqual(Profile.objects.get(user=b).followers_count, 1)

    def test_cannot_follow_yourself(self):
        a = make_user("eve")
        self.assertEqual(self.client_for(a).post("/api/users/eve/follow/").status_code, 400)


class PrivacyTests(MYYTestCase):
    def test_export_and_delete(self):
        user = make_user("fay")
        client = self.client_for(user)
        self.assertEqual(client.get("/api/privacy/export/").status_code, 200)
        self.assertEqual(client.post("/api/privacy/delete/", {"password": "wrong"}, format="json").status_code, 400)
        self.assertEqual(client.post("/api/privacy/delete/", {"password": "test-pass-12345"}, format="json").status_code, 204)
        self.assertFalse(User.objects.filter(username="fay").exists())

    def test_local_feed_needs_a_city(self):
        user = make_user("gus")
        res = self.client_for(user).patch("/api/privacy/", {"share_location": True}, format="json")
        self.assertEqual(res.status_code, 400)


class ProfilePhotoAndMentionTests(MYYTestCase):
    def test_avatar_accepts_own_upload_or_https_only(self):
        user = make_user("zoe")
        client = self.client_for(user)
        ok = client.patch("/api/users/zoe/", {"avatar_url": "/media/uploads/1/pic.png"}, format="json")
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok.data["avatar_url"], "/media/uploads/1/pic.png")
        self.assertEqual(client.patch("/api/users/zoe/", {"avatar_url": "http://evil.example/x.png"}, format="json").status_code, 400)
        self.assertEqual(client.patch("/api/users/zoe/", {"avatar_url": "/media/uploads/1/../x.png"}, format="json").status_code, 400)
        self.assertEqual(client.patch("/api/users/zoe/", {"avatar_url": ""}, format="json").data["avatar_url"], "")

    def test_mention_suggestions_hide_undiscoverable_users(self):
        me = make_user("mia")
        make_user("maple")
        make_user("mango", discoverable=False)
        names = [u["username"] for u in self.client_for(me).get("/api/users/suggest/?q=ma").data]
        self.assertIn("maple", names)
        self.assertNotIn("mango", names)


class NameTests(MYYTestCase):
    def register(self, **names):
        body = {"username": "newbie", "email": "newbie@example.com", "password": "a-Strong-pass-77", **names}
        return APIClient().post("/api/auth/register/", body, format="json")

    def test_first_and_last_name_are_required(self):
        res = self.register()
        self.assertEqual(res.status_code, 400)
        self.assertIn("first_name", res.data["errors"])
        self.assertIn("last_name", res.data["errors"])

    def test_names_must_be_letters(self):
        res = self.register(first_name="R2D2", last_name="<b>x</b>")
        self.assertEqual(res.status_code, 400)

    def test_names_allow_accents_and_hyphens(self):
        res = self.register(first_name="José", last_name="O'Brien-Lé")
        self.assertEqual(res.status_code, 201)

    def test_edit_names_on_profile(self):
        user = make_user("kim")
        res = self.client_for(user).patch("/api/users/kim/", {"first_name": "Kimberly", "last_name": "Lee"}, format="json")
        self.assertEqual(res.data["display_name"], "Kimberly Lee")
        bad = self.client_for(user).patch("/api/users/kim/", {"first_name": ""}, format="json")
        self.assertEqual(bad.status_code, 400)

    def test_search_finds_people_by_name(self):
        me, _ = make_user("lee"), make_user("zed")
        found = self.client_for(me).get("/api/search/?q=Tester").data["users"]
        self.assertTrue(any(u["username"] == "zed" for u in found))


class BannerTests(MYYTestCase):
    def test_banner_accepts_presets_and_own_uploads_only(self):
        user = make_user("bea")
        client = self.client_for(user)
        self.assertEqual(client.patch("/api/users/bea/", {"banner_url": "preset:sunset"}, format="json").data["banner_url"], "preset:sunset")
        self.assertEqual(client.patch("/api/users/bea/", {"banner_url": "/media/uploads/1/wide.jpg"}, format="json").status_code, 200)
        self.assertEqual(client.patch("/api/users/bea/", {"banner_url": "preset:nope"}, format="json").status_code, 400)
        self.assertEqual(client.patch("/api/users/bea/", {"banner_url": "https://evil.example/x.jpg"}, format="json").status_code, 400)
        self.assertEqual(client.patch("/api/users/bea/", {"banner_url": ""}, format="json").data["banner_url"], "")

    def test_only_the_owner_can_change_a_banner(self):
        make_user("cy"), make_user("dee")
        res = self.client_for(User.objects.get(username="dee")).patch("/api/users/cy/", {"banner_url": "preset:ocean"}, format="json")
        self.assertEqual(res.status_code, 403)
