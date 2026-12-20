from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core import signing
from django.test import TestCase, override_settings
from django.urls import path
from django.utils import timezone

from store.models import McpGrant, McpWriteAudit, QuoteRequest
from . import offers
from .mcp_api import invoke, save_offer

urlpatterns = [
    path("offer/<str:token>/", offers.offer_view, name="offer_view"),
    path("offer/<str:token>/pdf/", offers.offer_pdf, name="offer_pdf"),
]


@override_settings(ROOT_URLCONF=__name__, PUBLIC_ORIGIN="https://limona.ge",
                   SHEET_FABRICATION_TETRI_PER_M=500)
class OfferTests(TestCase):
    def setUp(self):
        user = get_user_model().objects.create_superuser("offer-admin", "test@example.com", "test-password")
        self.grant = McpGrant.objects.create(
            user=user, scopes="mcp:read mcp:write", client_digest="client",
            redirect_uri="https://chatgpt.com/connector_platform_oauth_redirect",
            challenge="challenge", code_digest="offer-code",
            code_expires=timezone.now() + timedelta(minutes=5),
        )
        self.args = {
            "customer_name": "თელეთი", "phone": "+995555000000", "customer_type": "company",
            "items": [
                {"name": "კეხი", "section": "შენობა №1", "sheet": "zinc-50-1250--",
                 "profile": "flat", "a": 312, "length": 2000, "coverage_mm": 4000, "overlap_mm": 100},
                {"name": "ღარი", "section": "შენობა №2", "sheet": "zinc-50-1250--",
                 "profile": "flat", "a": 312, "length": 2000, "quantity": 2},
            ],
        }

    def create(self):
        result = save_offer("create_offer", self.args, self.grant)
        self.obj = QuoteRequest.objects.get(pk=result["offer_id"])
        return result

    def token(self):
        return signing.Signer(salt="limona-offer-link-v1").sign(str(self.obj.pk))

    def test_mcp_returns_stable_view_and_pdf_links(self):
        result = self.create()
        self.assertIn("/offer/", result["share_url"])
        self.assertTrue(result["pdf_url"].endswith("/pdf/"))
        self.assertEqual(invoke("get_offer", {"offer_id": self.obj.pk})["share_url"], result["share_url"])
        self.assertEqual(invoke("list_offers", {})["offers"][0]["pdf_url"], result["pdf_url"])
        self.assertEqual(self.obj.quantity, 5)
        self.assertTrue(McpWriteAudit.objects.filter(tool="create_offer", target=str(self.obj.pk)).exists())
        updated = save_offer("update_offer", {"offer_id": self.obj.pk, **self.args}, self.grant)
        self.assertEqual(updated["share_url"], result["share_url"])

    def test_public_html_escapes_and_hides_private_fields(self):
        self.create()
        self.obj.staff_note = "INTERNAL_SECRET"
        self.obj.customer_name = "<script>alert(1)</script>"
        self.obj.configuration["private_cost"] = "PRIVATE_COST"
        self.obj.configuration["items"][0]["estimate"]["material_purchase_estimate"] = "PURCHASE_SECRET"
        self.obj.save()
        response = self.client.get(f"/offer/{self.token()}/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "&lt;script&gt;")
        self.assertNotContains(response, "<script>")
        for secret in ("INTERNAL_SECRET", "PRIVATE_COST", "PURCHASE_SECRET", "+995555000000"):
            self.assertNotContains(response, secret)
        self.assertEqual(response["Referrer-Policy"], "no-referrer")
        self.assertIn("noindex", response["X-Robots-Tag"])
        self.assertIn("no-store", response["Cache-Control"])

    def test_public_groups_and_pdf(self):
        self.create()
        data = offers.customer_offer(self.obj)
        self.assertEqual([g["name"] for g in data["groups"]], ["შენობა №1", "შენობა №2"])
        self.assertEqual(sum(g["total"] for g in data["groups"]), self.obj.quoted_price)
        self.assertEqual(data["material_total"] + data["work_total"], self.obj.quoted_price)
        response = self.client.get(f"/offer/{self.token()}/pdf/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertTrue(response.content.startswith(b"%PDF-"))
        self.assertIn("attachment;", response["Content-Disposition"])
        self.assertGreater(len(response.content), 5000)

    def test_invalid_or_nonoffer_tokens_are_not_accessible(self):
        self.create()
        self.assertEqual(self.client.get("/offer/1/").status_code, 404)
        token = self.token()
        self.assertEqual(self.client.get(f"/offer/{token}tampered/").status_code, 404)
        self.obj.configuration = {}
        self.obj.save()
        self.assertEqual(self.client.get(f"/offer/{token}/").status_code, 404)
        self.assertEqual(self.client.post(f"/offer/{token}/").status_code, 405)

    def test_readonly_grant_cannot_create(self):
        self.grant.scopes = "mcp:read"
        self.grant.save()
        with self.assertRaises(ValueError):
            save_offer("create_offer", self.args, self.grant)
        self.assertEqual(QuoteRequest.objects.count(), 0)
