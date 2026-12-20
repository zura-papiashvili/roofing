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

    def test_dashboard_counts_and_permissions(self):
        from django.utils import timezone
        from store.models import DailyPublicEvent
        self.client.post("/quote/", self.data)
        DailyPublicEvent.objects.create(day=timezone.localdate(),event="view",page="home",language="ka",count=12)
        self.client.force_login(get_user_model().objects.create_user("staff",is_staff=True))
        response = self.client.get("/admin/")
        self.assertNotContains(response,"სულ მოთხოვნები")
        self.assertNotContains(response,"გვერდის ნახვები")
        self.client.force_login(get_user_model().objects.create_superuser("manager",password="test"))
        response = self.client.get("/admin/")
        self.assertContains(response,"სულ მოთხოვნები")
        self.assertContains(response,"გვერდის ნახვები")
        self.assertEqual(response.context["crm"]["kpis"][0]["value"],1)
        self.assertEqual(response.context["analytics"][0]["value"],12)

    def test_photo_upload_and_published_route(self):
        from io import BytesIO
        from PIL import Image
        from django.core.files.uploadedfile import SimpleUploadedFile
        from store.photo_upload import prepare_photo
        from django.core.exceptions import ValidationError
        stream=BytesIO()
        Image.new("RGB",(1800,900),"red").save(stream,"PNG")
        upload=SimpleUploadedFile("image.png",stream.getvalue(),content_type="image/png")
        data=prepare_photo(upload)
        self.assertLessEqual(len(data),400*1024)
        self.assertEqual(Image.open(BytesIO(data)).size,(1600,800))
        self.product.photo_data=data
        self.product.save()
        self.assertContains(self.client.get("/products/example/"),"/photos/example/")
        response=self.client.get("/photos/example/")
        self.assertEqual(response["Content-Type"],"image/jpeg")
        self.assertEqual(self.client.get("/photos/example/",HTTP_IF_NONE_MATCH=response["ETag"]).status_code,304)
        self.product.published=False
        self.product.save()
        self.assertEqual(self.client.get("/photos/example/").status_code,404)
        with self.assertRaises(ValidationError):
            prepare_photo(SimpleUploadedFile("fake.png",b"not an image"))

    @override_settings(LIMONA_TELEGRAM_TOKEN="123:fake",LIMONA_TELEGRAM_CHAT_ID="123")
    def test_notification_without_contact_data(self):
        from unittest.mock import patch
        import json
        with patch("roofing.notifications.urlopen") as send:
            send.return_value.__enter__.return_value.read.return_value=b'{"ok":true}'
            self.assertEqual(self.client.post("/quote/", self.data).status_code,302)
            q=QuoteRequest.objects.get()
            self.assertIsNotNone(q.telegram_sent_at)
            body=json.loads(send.call_args.args[0].data)
            self.assertIn(str(q.pk),body["text"])
            self.assertNotIn(self.data["phone"],body["text"])
            self.assertNotIn(self.data["customer_name"],body["text"])


    @override_settings(QUOTE_REQUESTS_ENABLED=False)
    def test_public_profile_without_online_quote(self):
        self.product.profile = "ridge"
        self.product.dimension_limits = {"a":[100,300],"b":[100,300],"length":[100,3000]}
        self.product.save()
        for prefix in ("/","/ru/","/en/"):
            response = self.client.get(prefix+"products/example/")
            self.assertContains(response,'id="product-profile"')
            self.assertContains(response,'id="profile-a"')
            self.assertContains(response,'min="100" max="300"')
            self.assertContains(response,'id="profile-area"')
        self.product.profile = ""
        self.product.dimension_limits = {}
        self.product.save()
        self.assertNotContains(self.client.get("/products/example/"),'id="product-profile"')

    def test_workshop_order_permissions_and_conversion(self):
        from decimal import Decimal
        from store.models import WorkshopOrder
        self.client.post("/quote/",self.data)
        quote = QuoteRequest.objects.get()
        url = "/admin/store/quoterequest/"
        orders_url = "/admin/store/workshoporder/"
        self.client.force_login(get_user_model().objects.create_user("orderstaff",is_staff=True))
        self.assertEqual(self.client.get(orders_url).status_code,403)
        self.client.force_login(get_user_model().objects.create_superuser("orderowner",password="test"))
        data={"action":"create_workshop_orders","_selected_action":str(quote.pk)}
        self.client.post(url,data)
        self.assertFalse(WorkshopOrder.objects.exists())
        quote.status=QuoteRequest.Status.ACCEPTED
        quote.quoted_price=Decimal("120.00")
        quote.save()
        self.assertEqual(self.client.post(url,data).status_code,302)
        self.client.post(url,data)
        order=WorkshopOrder.objects.get()
        self.assertEqual(order.quote,quote)
        self.assertEqual(order.total,Decimal("120.00"))
        order.paid=Decimal("30.00")
        order.cost=Decimal("75.00")
        self.assertEqual(order.balance,Decimal("90.00"))
        self.assertEqual(order.gross_margin,Decimal("45.00"))
        self.assertContains(self.client.get(orders_url),quote.customer_name)
        self.assertEqual(self.client.get("/admin/").context["orders"]["open"],1)
        self.assertEqual(self.client.get(orders_url+str(order.pk)+"/delete/").status_code,403)
        from django.core.exceptions import ValidationError
        order.paid=Decimal("121.00")
        with self.assertRaises(ValidationError):
            order.full_clean()


class ProspectTests(TestCase):
    def test_admin_permissions_and_search(self):
        from store.models import Prospect
        from django.urls import reverse
        url = reverse("limona_admin:store_prospect_changelist")
        self.assertEqual(self.client.get(url).status_code, 302)
        self.client.force_login(get_user_model().objects.create_user("prospect_staff", is_staff=True))
        self.assertEqual(self.client.get(url).status_code, 403)
        self.assertNotContains(self.client.get("/admin/"), "კლიენტების ბაზა")
        self.client.force_login(get_user_model().objects.create_superuser("prospect_admin", password="test"))
        Prospect.objects.create(company="Test Roofing", project="Warehouse", source="state_tender", source_reference="NAT-TEST", priority="high")
        self.assertContains(self.client.get(url, {"q": "Test Roofing"}), "Test Roofing")
        self.assertNotContains(self.client.get(url, {"q": "Missing prospect"}), "Test Roofing")
        self.assertContains(self.client.get("/admin/"), "კლიენტების ბაზა")
        self.assertEqual(self.client.get(reverse("limona_admin:store_prospect_add")).status_code, 200)

    def test_source_duplicate_constraint(self):
        from django.db import IntegrityError, transaction
        from store.models import Prospect
        data = {"company": "Test Company", "source": "permit", "source_reference": "PERMIT-TEST"}
        Prospect.objects.create(**data)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Prospect.objects.create(**data)
        Prospect.objects.create(**{**data, "company": "Another Company"})
        Prospect.objects.create(company="Manual", source="other")
        Prospect.objects.create(company="Manual", source="other")
