from uuid import uuid4

from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from .models import QuoteRequest


@override_settings(LIMONA_DEV_MODE=False)
class CalculatorContactsTests(TestCase):
    def setUp(self):
        self.path = reverse("calculator_contact")
        self.data = dict(first="ანა", last="ტესტი", phone="555 123 456", lang="ka",
                         source="direct", key=str(uuid4()), kind="roof", summary="10 × 8")

    def test_validation_and_csrf(self):
        self.assertEqual(Client(enforce_csrf_checks=True).post(self.path, self.data).status_code, 403)
        for key, value in [("first", ""), ("last", " "), ("phone", "123"), ("kind", "unit")]:
            self.assertEqual(self.client.post(self.path, {**self.data, key: value}).status_code, 400)
        self.assertFalse(QuoteRequest.objects.exists())

    def test_retry_and_private_dashboard(self):
        for _ in range(2):
            self.assertTrue(self.client.post(self.path, self.data).json()["ok"])
        record = QuoteRequest.objects.get()
        self.assertEqual(record.phone, "+995555123456")
        self.assertEqual(record.customer_name, "ანა ტესტი")
        url = reverse("calculator_panel")
        self.assertEqual(self.client.get(url).status_code, 302)
        user = get_user_model().objects.create_user(username="viewer", is_staff=True)
        self.client.force_login(user)
        self.assertEqual(self.client.get(url).status_code, 403)
        user.is_superuser = True
        user.save()
        self.assertContains(self.client.get(url), record.phone)
