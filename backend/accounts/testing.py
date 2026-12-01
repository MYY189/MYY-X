"""Helpers shared by the test suites."""
from django.contrib.auth import get_user_model
from django.core.cache import cache
from rest_framework.test import APIClient, APITestCase

from .models import Profile

User = get_user_model()


def make_user(name, password="test-pass-12345", **profile):
    user = User.objects.create_user(
        username=name, email=f"{name}@example.com", password=password, first_name=name.title(), last_name="Tester"
    )
    Profile.objects.create(user=user, email_verified=True, **profile)
    return user


class MYYTestCase(APITestCase):
    def setUp(self):
        cache.clear()  # rate limits live in the cache; start every test fresh

    def client_for(self, user):
        client = APIClient()
        client.force_authenticate(user=user)
        return client
