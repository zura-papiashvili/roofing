from django.test import TestCase, override_settings
from django.contrib.auth import get_user_model
from store.models import CatalogueCategory, CatalogueProduct


@override_settings(PUBLIC_ORIGIN="https://roofing.example", PUBLIC_INDEXING_ENABLED=True, LIMONA_DEV_MODE=False)
class PublicSeoTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        category = CatalogueCategory.objects.create(slug="test", name_ka="კატეგორია", name_ru="Категория", name_en="Category")
        for slug, published in (("visible", True), ("draft", False)):
            CatalogueProduct.objects.create(category=category, slug=slug, name_ka="დეტალი", name_ru="Деталь", name_en="Component", description_ka="აღწერა", description_ru="Описание", description_en="Description", published=published, featured=True)

    def test_languages_and_canonical(self):
        for lang, prefix, name in (("ka", "/", "ლიმონა"), ("ru", "/ru/", "Лимона"), ("en", "/en/", "LIMONA")):
            response = self.client.get(prefix, HTTP_ACCEPT_LANGUAGE="ru")
            self.assertContains(response, f'<html lang="{lang}">')
            self.assertContains(response, name)
            self.assertContains(response, f'rel="canonical" href="https://roofing.example{prefix}"')
            for code, path in (("ka", "/"), ("ru", "/ru/"), ("en", "/en/")):
                self.assertContains(response, f'hreflang="{code}" href="https://roofing.example{path}"')
            self.assertContains(response, "https://www.facebook.com/VakhoRoof")
            self.assertEqual(response.headers["X-Robots-Tag"], "index, follow")

    def test_catalogue_and_product_localization(self):
        for prefix, name in (("/", "დეტალი"), ("/ru/", "Деталь"), ("/en/", "Component")):
            self.assertContains(self.client.get(prefix + "products/"), name)
            detail = self.client.get(prefix + "products/visible/")
            self.assertContains(detail, name)
            self.assertContains(detail, 'href="https://roofing.example/en/products/visible/"')
            self.assertEqual(self.client.get(prefix + "products/draft/").status_code, 404)
        self.assertContains(self.client.get("/en/products/?q=unmatched"), "No products found.")
        self.assertEqual(self.client.get("/en/products/?q=Component").headers["X-Robots-Tag"], "noindex, follow")

    def test_roof_builder_and_technical_preview(self):
        from decimal import Decimal
        CatalogueProduct.objects.filter(slug="visible").update(price_per_meter=Decimal("7.50"))
        for prefix in ("/", "/ru/", "/en/"):
            detail = self.client.get(prefix + "products/visible/")
            self.assertContains(detail, 'data-tech-product="visible"')
            self.assertContains(detail, 'data-tech-color="3005"')
            self.assertContains(detail, 'data-product-quote=')
            builder = self.client.get(prefix + "roof-builder/")
            self.assertContains(builder, 'id="rb-canvas"')
            self.assertContains(builder, 'id="roof-builder-config"')
            self.assertContains(builder, 'rb-global-palette')
            self.assertContains(builder, 'rb-swatch-chip')
            self.assertContains(builder, 'id="rb-all-color"')
            self.assertContains(builder, 'value="hip"')
            self.assertContains(builder, 'value="cross"')
            self.assertEqual(builder.context["config"]["products"][0]["meter"], "7.50")
            self.assertNotIn("draft", [p["slug"] for p in builder.context["config"]["products"]])
        self.assertContains(self.client.get("/sitemap.xml"), "/en/roof-builder/")
        response = self.client.get("/quote/", {"roof_details": "Roof 10 x 8 m"})
        self.assertEqual(response.context["form"].initial["details"], "Roof 10 x 8 m")
        response = self.client.get("/en/quote/visible/", {"preview_color": "3005"})
        self.assertEqual(response.context["form"].initial["color"], "RAL 3005")

    def test_sitemap_only_published(self):
        response = self.client.get("/sitemap.xml")
        self.assertContains(response, "<loc>https://roofing.example/en/products/visible/</loc>")
        self.assertNotContains(response, "/draft/")
        self.assertNotContains(response, "/admin/")

    @override_settings(PUBLIC_INDEXING_ENABLED=False)
    def test_preview_noindex(self):
        self.assertEqual(self.client.get("/").headers["X-Robots-Tag"], "noindex, follow")
        self.assertContains(self.client.get("/robots.txt"), "Disallow: /")
        self.assertNotContains(self.client.get("/sitemap.xml"), "<loc>")
        from django.http import HttpResponse
        from .public_seo import PublicIndexingMiddleware
        def private_view(request):
            resp = HttpResponse("private", content_type="text/html")
            resp["X-Robots-Tag"] = "noindex, nofollow, noarchive"
            return resp
        middleware = PublicIndexingMiddleware(private_view)
        self.assertEqual(middleware(None).headers["X-Robots-Tag"], "noindex, nofollow, noarchive")

    def test_admin_and_legacy(self):
        self.assertEqual(self.client.get("/admin/").status_code, 302)
        self.assertEqual(self.client.get("/admin/login/").headers["X-Robots-Tag"], "noindex, follow")
        user = get_user_model().objects.create_superuser("testadmin", password="test-password")
        self.client.force_login(user)
        self.assertContains(self.client.get("/admin/"), "LIMONA")
        self.assertEqual(self.client.get("/admin/store/catalogueproduct/").status_code, 200)
        for path in ("/store/", "/store/checkout/", "/legacy/", "/restricted/"):
            self.assertEqual(self.client.get(path).status_code, 404)

    def test_empty_catalogue_not_indexed(self):
        CatalogueProduct.objects.update(published=False)
        self.assertEqual(self.client.get("/products/").headers["X-Robots-Tag"], "noindex, follow")
        self.assertNotContains(self.client.get("/sitemap.xml"), "/products/")
        self.assertContains(self.client.get("/"), 'https://schema.org/LocalBusiness')
        self.assertContains(self.client.get("/robots.txt"), "Disallow: /survey/")

    @override_settings(PUBLIC_ANALYTICS_ENABLED=True)
    def test_aggregate_analytics(self):
        from urllib.parse import urlencode
        from store.models import DailyPublicEvent
        from django.test import Client
        client = Client(enforce_csrf_checks=True)
        self.assertContains(client.get("/en/"), "limona-analytics")
        payload = {"event":"call", "page":"home", "lang":"en"}
        path = "/analytics/event/"
        self.assertEqual(client.post(path, urlencode(payload), content_type="application/x-www-form-urlencoded").status_code, 403)
        payload["csrfmiddlewaretoken"] = client.cookies["csrftoken"].value
        def send(data, **headers):
            return client.post(path, urlencode(data), content_type="application/x-www-form-urlencoded", **headers)
        self.assertEqual(send(payload).status_code, 204)
        self.assertEqual(send(payload).status_code, 204)
        self.assertEqual(send(payload, HTTP_DNT="1").status_code, 204)
        self.assertEqual(send({**payload,"event":"arbitrary"}).status_code, 400)
        self.assertEqual(send({**payload,"phone":"123"}).status_code, 400)
        self.assertEqual(DailyPublicEvent.objects.get().count, 2)
        self.assertEqual(self.client.get(path).status_code, 405)

    def test_workshop_visit_cta_and_unit_prices(self):
        from decimal import Decimal
        from .public_seo import MAPS_URL
        product = CatalogueProduct.objects.get(slug="visible")
        product.price_per_meter = Decimal("12.50")
        product.price_per_piece = Decimal("5.00")
        product.save()
        for prefix, heading in (("/", "ეწვიეთ ჩვენს საწარმოს"), ("/ru/", "Посетите наше производство"), ("/en/", "Visit our workshop")):
            response = self.client.get(prefix)
            self.assertContains(response, heading)
            self.assertContains(response, MAPS_URL.replace("&", "&amp;"))
            self.assertContains(response, "mobile-contact")
        detail = self.client.get("/en/products/visible/")
        self.assertContains(detail, "₾ / m")
        self.assertContains(detail, "₾ / piece")

    def test_maps_link_uses_shared_workshop_location(self):
        from .public_seo import MAPS_URL
        self.assertEqual(MAPS_URL, "https://maps.app.goo.gl/947jMLUvWMvmon7S9?g_st=ac")
        for path in ("/", "/ru/", "/en/", "/products/visible/"):
            self.assertContains(self.client.get(path), MAPS_URL)

    def test_manual_workshop_visit(self):
        from store.models import WorkshopVisit
        self.client.force_login(get_user_model().objects.create_user("visitor_staff", is_staff=True))
        self.assertEqual(self.client.get("/admin/store/workshopvisit/add/").status_code,403)
        self.client.force_login(get_user_model().objects.create_superuser("workshop_manager",password="test"))
        response = self.client.post("/admin/store/workshopvisit/add/", {"source":"google","ordered":"on","_save":"1"})
        self.assertEqual(response.status_code,302)
        self.assertEqual(WorkshopVisit.objects.filter(source="google",ordered=True).count(),1)
        self.assertEqual(self.client.get("/admin/").context["visits"],{"total":1,"ordered":1})

    @override_settings(PUBLIC_ORIGIN="https://limona.ge", ALLOWED_HOSTS=["limona.ge", "roofing-vip.vercel.app"])
    def test_custom_domain_seo(self):
        for host in ("limona.ge", "roofing-vip.vercel.app"):
            response = self.client.get("/en/", secure=True, HTTP_HOST=host)
            self.assertContains(response, 'rel="canonical" href="https://limona.ge/en/"')
            self.assertContains(response, 'hreflang="ka" href="https://limona.ge/"')
        self.assertContains(self.client.get("/robots.txt", HTTP_HOST="limona.ge"), "Sitemap: https://limona.ge/sitemap.xml")
        self.assertContains(self.client.get("/sitemap.xml", HTTP_HOST="limona.ge"), "<loc>https://limona.ge/</loc>")


    def test_localized_market_copy_and_estimate(self):
        from decimal import Decimal
        for prefix, heading, faq in (("/", "50-წლიანი გამოცდილება", "ხშირად დასმული კითხვები"), ("/ru/", "50 лет опыта", "Частые вопросы"), ("/en/", "50 years of experience", "Frequently asked questions")):
            response = self.client.get(prefix)
            self.assertContains(response, heading)
            self.assertContains(response, faq)
            self.assertNotContains(response, "unit-estimate")
        self.assertNotContains(self.client.get("/en/products/visible/"), 'id="unit-estimate"')
        CatalogueProduct.objects.filter(slug="visible").update(price_per_meter=Decimal("12.50"))
        for prefix in ("/", "/ru/", "/en/"):
            detail = self.client.get(prefix+"products/visible/")
            self.assertContains(detail, 'id="unit-estimate"')
            self.assertContains(detail, 'data-price="12.50"')
            self.assertNotContains(detail, 'value="piece"')

    def test_product_json_ld_category(self):
        import json
        from .public_seo import product_json_ld

        base = {"name": "Window sill", "description": "Exterior sill", "material": "", "price_per_meter": None, "price_per_piece": None}
        # Unknown category is omitted rather than sending localized free text
        unknown = json.loads(product_json_ld({**base, "slug": "custom-item"}, "ka", "", "https://limona.ge/products/custom-item/", "test"))
        self.assertNotIn("category", unknown)
        # Known category slug maps to official Google Product Taxonomy path
        sill = json.loads(product_json_ld({**base, "slug": "window-sill"}, "ka", "", "https://limona.ge/products/window-sill/", "other-metal"))
        self.assertEqual(sill["category"], "Hardware > Building Materials")
        # Known product slug overrides category with more specific taxonomy path
        gutter = json.loads(product_json_ld({**base, "slug": "gutter"}, "ka", "", "https://limona.ge/products/gutter/", "rainwater"))
        self.assertEqual(gutter["category"], "Hardware > Building Materials > Gutters")
        ridge = json.loads(product_json_ld({**base, "slug": "ridge"}, "ru", "", "https://limona.ge/ru/products/ridge/", "roof-details"))
        self.assertEqual(ridge["category"], "Hardware > Building Materials > Roof Flashings")
        bracket = json.loads(product_json_ld({**base, "slug": "gutter-bracket"}, "en", "", "https://limona.ge/en/products/gutter-bracket/", "rainwater"))
        self.assertEqual(bracket["category"], "Hardware > Building Materials > Gutter Accessories")
        self.assertEqual(bracket["sku"], "gutter-bracket")
        # Priced product includes itemCondition in offers
        priced = json.loads(product_json_ld({**base, "slug": "window-sill", "price_per_meter": "12.50"}, "ka", "", "https://limona.ge/products/window-sill/", "other-metal"))
        self.assertEqual(priced["sku"], "window-sill")
        self.assertEqual(priced["offers"]["itemCondition"], "https://schema.org/NewCondition")
        self.assertEqual(priced["offers"]["hasMerchantReturnPolicy"]["applicableCountry"], "GE")
        self.assertEqual(priced["offers"]["hasMerchantReturnPolicy"]["returnPolicyCategory"], "https://schema.org/MerchantReturnNotPermitted")
        self.assertEqual(priced["offers"]["shippingDetails"]["shippingDestination"]["addressCountry"], "GE")
        self.assertEqual(priced["offers"]["shippingDetails"]["shippingRate"]["currency"], "GEL")
        self.assertEqual(priced["offers"]["shippingDetails"]["deliveryTime"]["handlingTime"]["minValue"], 1)
        self.assertEqual(priced["offers"]["shippingDetails"]["deliveryTime"]["handlingTime"]["maxValue"], 5)

