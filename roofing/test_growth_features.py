from decimal import Decimal
from io import BytesIO
from PIL import Image
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.utils import timezone
from store.models import CatalogueCategory, CatalogueProduct, CataloguePhoto, DailyPublicEvent, WorkshopVisit
from store.costing import CostForm, calculate_cost
from store.catalogue_admin import CataloguePhotoForm


@override_settings(LIMONA_DEV_MODE=False, PUBLIC_INDEXING_ENABLED=True, PUBLIC_ORIGIN="https://limona.ge", PUBLIC_ANALYTICS_ENABLED=True)
class GrowthFeaturesTests(TestCase):
    def setUp(self):
        self.cat = CatalogueCategory.objects.create(slug="roof-details", name_ka="სახურავი", name_ru="Кровля", name_en="Roof", description_en="Custom roof components")
        self.product = CatalogueProduct.objects.create(category=self.cat, slug="ridge", name_ka="კეხი", name_ru="Конёк", name_en="Ridge", published=True)

    def test_localized_category_seo_and_visibility(self):
        CatalogueCategory.objects.create(slug="empty", name_en="Empty", name_ka="ცარიელი", name_ru="Пусто")
        for prefix in ("/", "/ru/", "/en/"):
            path = prefix+"categories/roof-details/"
            response = self.client.get(path)
            self.assertContains(response, 'rel="canonical" href="https://limona.ge'+path+'"')
            self.assertContains(self.client.get(prefix), 'href="'+path+'"')
            self.assertEqual(response.headers["X-Robots-Tag"], "index, follow")
            self.assertEqual(self.client.get(path+"?page=1").headers["X-Robots-Tag"], "noindex, follow")
            self.assertEqual(self.client.get(prefix+"categories/empty/").status_code, 404)
        self.assertContains(self.client.get("/en/categories/roof-details/"), "Custom roof components")
        self.assertContains(self.client.get("/sitemap.xml"), "https://limona.ge/en/categories/roof-details/")
        self.assertNotContains(self.client.get("/sitemap.xml"), "categories/empty/")
        self.product.published = False
        self.product.save()
        self.assertEqual(self.client.get("/categories/roof-details/").status_code, 404)
        self.assertNotContains(self.client.get("/sitemap.xml"), "categories/roof-details/")

    def test_gallery_upload_and_private_drafts(self):
        buffer = BytesIO()
        Image.new("RGB", (100, 80), "red").save(buffer, "PNG")
        form = CataloguePhotoForm({"position":0, "alt_en":"Side view"}, {"upload":SimpleUploadedFile("photo.png",buffer.getvalue(),content_type="image/png")})
        self.assertTrue(form.is_valid(), form.errors)
        photo = form.save(commit=False)
        photo.product = self.product
        photo.save()
        other = CataloguePhoto.objects.create(product=self.product, photo_data=photo.photo_data, position=1, alt_en="Another view")
        first = f"/gallery-photo/{photo.pk}/"
        second = f"/gallery-photo/{other.pk}/"
        self.assertContains(self.client.get("/en/products/"), first)
        page = self.client.get("/en/products/ridge/")
        self.assertContains(page, first)
        self.assertContains(page, second)
        self.assertContains(page, "Another view")
        response = self.client.get(first)
        self.assertEqual(response["Content-Type"], "image/jpeg")
        self.assertEqual(self.client.get(first, HTTP_IF_NONE_MATCH=response["ETag"]).status_code, 304)
        invalid = CataloguePhotoForm({"position":1}, {"upload":SimpleUploadedFile("bad.png",b"bad",content_type="image/png")})
        self.assertFalse(invalid.is_valid())
        self.cat.active = False
        self.cat.save()
        self.assertEqual(self.client.get(first).status_code, 404)
        self.assertEqual(self.client.get(second).status_code, 404)

    def test_cost_calculator_permissions_and_decimal_math(self):
        path="/admin/cost-calculator/"
        self.assertEqual(self.client.get(path).status_code,302)
        self.client.force_login(get_user_model().objects.create_user("coststaff", is_staff=True))
        self.assertEqual(self.client.get(path).status_code,403)
        data = {"width":"400","material":"18","labor":"3","overhead":"0","waste":"5","margin":"30","length":"2","quantity":"3"}
        form = CostForm(data)
        self.assertTrue(form.is_valid(), form.errors)
        result = calculate_cost(form.cleaned_data)
        self.assertEqual(result["cost"],Decimal("10.56"))
        self.assertEqual(result["price"],Decimal("15.09"))
        self.assertEqual(result["total_price"],Decimal("90.54"))
        self.assertFalse(CostForm({**data,"margin":"100"}).is_valid())
        self.client.force_login(get_user_model().objects.create_superuser("costowner",password="test"))
        self.assertContains(self.client.post(path,data),"90")
        self.assertContains(self.client.get("/admin/"),path)

    def test_acquisition_aggregates_allowlist_and_privacy(self):
        from urllib.parse import urlencode
        client = Client(enforce_csrf_checks=True)
        page = client.get("/")
        self.assertContains(page,"limona_source")
        token=client.cookies["csrftoken"].value
        payload={"event":"view","page":"home","lang":"ka","source":"google_ads","csrfmiddlewaretoken":token}
        def send(data, **headers):
            return client.post("/analytics/event/",urlencode(data),content_type="application/x-www-form-urlencoded",**headers)
        self.assertEqual(send(payload).status_code,204)
        self.assertEqual(send(payload).status_code,204)
        self.assertEqual(send({**payload,"source":"facebook"}).status_code,204)
        self.assertEqual(send({**payload,"source":"bad@example.com"}).status_code,400)
        self.assertEqual(send({**payload,"campaign":"private"}).status_code,400)
        self.assertEqual(send(payload,HTTP_SEC_GPC="1").status_code,204)
        self.assertEqual(DailyPublicEvent.objects.get(source="google_ads").count,2)
        self.assertEqual(DailyPublicEvent.objects.get(source="facebook").count,1)
        WorkshopVisit.objects.create(source="google",ordered=True)
        WorkshopVisit.objects.create(source="google",ordered=False)
        self.client.force_login(get_user_model().objects.create_superuser("statsowner",password="test"))
        response=self.client.get("/admin/")
        self.assertEqual(response.context["web_sources"][0]["views"],2)
        self.assertEqual(response.context["visit_sources"][0]["rate"],50.0)
