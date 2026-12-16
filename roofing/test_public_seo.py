from django.test import SimpleTestCase, override_settings


@override_settings(PUBLIC_ORIGIN="https://roofing.example", PUBLIC_INDEXING_ENABLED=True,
                   LEGACY_ROUTES_ENABLED=False)
class PublicSeoTests(SimpleTestCase):
    def test_georgian_default_even_with_russian_browser(self):
        response = self.client.get("/", HTTP_ACCEPT_LANGUAGE="ru")
        self.assertContains(response, '<html lang="ka">')
        self.assertContains(response, "სახურავის აქსესუარების წარმოება")
        self.assertContains(response, 'rel="canonical" href="https://roofing.example/"')
        self.assertContains(response, 'hreflang="ru" href="https://roofing.example/ru/"')
        self.assertNotIn("X-Robots-Tag", response.headers)

    def test_russian_has_own_canonical(self):
        response = self.client.get("/ru/", HTTP_ACCEPT_LANGUAGE="ka")
        self.assertContains(response, '<html lang="ru">')
        self.assertContains(response, "Производство кровельных аксессуаров")
        self.assertContains(response, 'rel="canonical" href="https://roofing.example/ru/"')
        self.assertContains(response, 'hreflang="ka" href="https://roofing.example/"')

    def test_brand_is_localized_and_existing_facebook_link_preserved(self):
        for path, brand in (("/", "ლიმონა"), ("/ru/", "Лимона")):
            response = self.client.get(path)
            self.assertContains(response, brand)
            self.assertContains(response, 'property="og:site_name" content="LIMONA"')
            self.assertContains(response, "https://www.facebook.com/VakhoRoof")

    def test_sitemap_only_reviewed_pages(self):
        response = self.client.get("/sitemap.xml")
        self.assertContains(response, "<loc>https://roofing.example/</loc>")
        self.assertContains(response, "<loc>https://roofing.example/ru/</loc>")
        self.assertNotContains(response, "/store/")
        self.assertContains(self.client.get("/robots.txt"), "Sitemap: https://roofing.example/sitemap.xml")

    @override_settings(PUBLIC_INDEXING_ENABLED=False)
    def test_preview_is_not_indexed(self):
        self.assertEqual(self.client.get("/").headers["X-Robots-Tag"], "noindex, follow")
        self.assertContains(self.client.get("/robots.txt"), "Disallow: /")
        self.assertNotContains(self.client.get("/sitemap.xml"), "<loc>")

    def test_legacy_payment_and_admin_routes_disabled(self):
        for path in ("/store/", "/store/checkout/", "/store/checkout/create-payment-intent/",
                     "/admin/", "/legacy/", "/restricted/"):
            response = self.client.get(path)
            self.assertEqual(response.status_code, 404)
            self.assertEqual(response.headers["X-Robots-Tag"], "noindex")
        self.assertEqual(self.client.post("/store/checkout/create-payment-intent/").status_code, 404)
