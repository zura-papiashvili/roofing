from django.test import TestCase, Client, override_settings
from django.contrib.auth import get_user_model
from store.models import CatalogueCategory, CatalogueProduct, QuoteRequest

@override_settings(LIMONA_DEV_MODE=False, QUOTE_REQUESTS_ENABLED=True, PUBLIC_INDEXING_ENABLED=True)
class QuoteTests(TestCase):
    def setUp(self):
        c = CatalogueCategory.objects.create(slug="parts",name_ka="დეტალები",name_ru="Детали",name_en="Parts")
        self.product = CatalogueProduct.objects.create(category=c,slug="example",name_ka="ნიმუში",name_ru="Пример",name_en="Example",description_ka="ა",description_ru="б",description_en="c",published=True)
        self.data = {"customer_name":"Test customer","phone":"+995555123456","quantity":4,"dimensions":"100 x 200 mm","consent":"on"}

    def test_quote_submission_and_duplicate(self):
        self.assertContains(self.client.get("/en/quote/example/"), "Request a quote")
        response = self.client.post("/en/quote/example/", self.data)
        self.assertRedirects(response, "/en/quote/example/")
        q = QuoteRequest.objects.get()
        self.assertEqual((q.product, q.product_name, q.locale, q.quantity, q.status), (self.product,"Example","en",4,"new"))
        self.client.post("/en/quote/example/", self.data)
        self.assertEqual(QuoteRequest.objects.count(),1)

    def test_invalid_and_honeypot(self):
        for data in ({**self.data,"phone":"abc"},{**self.data,"consent":""},{**self.data,"website":"spam"}):
            self.assertEqual(self.client.post("/quote/",data).status_code,200)
        self.assertFalse(QuoteRequest.objects.exists())

    def test_csrf(self):
        self.assertEqual(Client(enforce_csrf_checks=True).post("/quote/",self.data).status_code,403)

    @override_settings(QUOTE_REQUESTS_ENABLED=False)
    def test_disabled(self):
        self.assertContains(self.client.get("/en/quote/"), "not enabled")
        self.assertEqual(self.client.post("/en/quote/",self.data).status_code,404)
        self.assertFalse(QuoteRequest.objects.exists())

    def test_noindex_and_admin_permissions(self):
        self.assertEqual(self.client.get("/quote/").headers["X-Robots-Tag"],"noindex, follow")
        self.assertEqual(self.client.get("/admin/store/quoterequest/").status_code,302)
        self.client.force_login(get_user_model().objects.create_superuser("admin",password="test-pass"))
        self.assertEqual(self.client.get("/admin/store/quoterequest/").status_code,200)

    def test_configurator_and_customer(self):
        from store.models import Customer
        self.product.profile = "l"
        self.product.dimension_limits = {"a":[20,300], "length":[100,3000]}
        self.product.full_clean()
        self.product.save()
        page = self.client.get("/en/quote/example/")
        self.assertContains(page, "dim_a")
        self.assertContains(page, "Component dimensions")
        invalid = {**self.data,"dim_a":19,"dim_b":40,"dim_length":1200}
        self.assertEqual(self.client.post("/en/quote/example/", invalid).status_code, 200)
        self.assertFalse(QuoteRequest.objects.exists())
        valid = {**invalid,"dim_a":50}
        self.assertEqual(self.client.post("/en/quote/example/",valid).status_code,302)
        q = QuoteRequest.objects.get()
        self.assertEqual(q.configuration,{"profile":"l","dimensions_mm":{"a":50,"b":40,"length":1200}})
        self.assertEqual(q.customer.phone_key,"+995555123456")
        other = Client()
        self.assertEqual(other.post("/quote/",{**self.data,"phone":"555 123 456"}).status_code,302)
        self.assertEqual(Customer.objects.count(),1)
        self.assertEqual(QuoteRequest.objects.filter(customer=q.customer).count(),2)

    def test_profile_limits_validation(self):
        from django.core.exceptions import ValidationError
        self.product.profile = "flat"
        for limits in ({"b":[1,20]}, {"a":[50,10]}, {"a":["1",10]}):
            self.product.dimension_limits = limits
            with self.assertRaises(ValidationError):
                self.product.full_clean()
