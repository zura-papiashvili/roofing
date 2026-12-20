from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core import signing
from django.test import TestCase, override_settings
from django.urls import path
from django.utils import timezone

from store.models import CatalogueCategory, CatalogueProduct, McpGrant, McpWriteAudit, QuoteRequest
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

    def catalogue_product(self):
        category = CatalogueCategory.objects.create(slug="hardware", name_ka="აქსესუარები",
                                                    name_en="Hardware", name_ru="Аксессуары")
        return CatalogueProduct.objects.create(
            slug="elbow-test", category=category, name_ka="მუხლი", name_en="Elbow", name_ru="Колено",
            description_ka="მუხლი", description_en="Elbow", description_ru="Колено",
            published=True, price_per_piece=Decimal("15.00"),
        )

    def test_catalogue_prices_and_sections_are_saved_without_fake_dimensions(self):
        product = self.catalogue_product()
        self.args["items"].append({
            "name": "თელეთი №1 | მუხლი", "product_id": product.pk, "quantity": 8,
        })
        result = self.create()
        saved = self.obj.configuration["items"][-1]
        self.assertEqual(saved["input"], {"name": "მუხლი", "section": "თელეთი №1",
                                         "product_id": product.pk, "quantity": 8})
        self.assertEqual(saved["estimate"]["total"], "120.00")
        self.assertEqual(saved["estimate"]["work"], "0.00")
        data = offers.customer_offer(self.obj)
        self.assertEqual(data["catalogue_total"], Decimal("120.00"))
        self.assertEqual(data["catalogue_total"] + data["material_total"] + data["work_total"], self.obj.quoted_price)
        self.assertTrue(data["groups"][-1]["items"][0]["is_catalogue"])
        self.assertIsNone(data["groups"][-1]["items"][0]["overlap_mm"])
        original_total = self.obj.quoted_price
        product.price_per_piece = Decimal("99.00")
        product.save()
        self.assertEqual(invoke("get_offer", {"offer_id": result["offer_id"]})["total"], original_total)

    def test_legacy_mcp_clients_can_add_real_catalogue_products(self):
        product = self.catalogue_product()
        self.args["items"] = [{
            "name": "მილის მუხლი", "sheet": f"product:{product.pk}", "quantity": 8,
            "profile": "flat", "a": 1, "length": 200,
        }]
        self.create()
        self.assertEqual(self.obj.quoted_price, Decimal("120.00"))
        self.assertNotIn("a", self.obj.configuration["items"][0]["input"])
        response = self.client.get(f"/offer/{self.token()}/")
        self.assertContains(response, "მზა აქსესუარი")
        self.assertNotContains(response, "გადადება:")
        response = self.client.get(f"/offer/{self.token()}/pdf/")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.content.startswith(b"%PDF-"))

    def test_unpriced_catalogue_items_do_not_save_partial_offers(self):
        product = self.catalogue_product()
        product.price_per_piece = None
        product.save()
        self.args["items"].append({"name": "მუხლი", "product_id": product.pk, "quantity": 8})
        with self.assertRaises(ValueError):
            save_offer("create_offer", self.args, self.grant)
        self.assertEqual(QuoteRequest.objects.count(), 0)

    def test_catalogue_items_cannot_select_a_conflicting_sheet(self):
        product = self.catalogue_product()
        self.args["items"] = [{"name": "მუხლი", "product_id": product.pk, "quantity": 8,
                               "sheet": "zinc-50-1250--"}]
        with self.assertRaises(ValueError):
            save_offer("create_offer", self.args, self.grant)

