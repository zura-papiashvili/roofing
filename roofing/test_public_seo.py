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

    def test_admin_and_legacy(self):
        self.assertEqual(self.client.get("/admin/").status_code, 302)
        self.assertEqual(self.client.get("/admin/login/").headers["X-Robots-Tag"], "noindex, follow")
        user = get_user_model().objects.create_superuser("testadmin", password="test-password")
        self.client.force_login(user)
        self.assertContains(self.client.get("/admin/"), "LIMONA")
        self.assertEqual(self.client.get("/admin/store/catalogueproduct/").status_code, 200)
        for path in ("/store/", "/store/checkout/", "/legacy/", "/restricted/"):
            self.assertEqual(self.client.get(path).status_code, 404)
