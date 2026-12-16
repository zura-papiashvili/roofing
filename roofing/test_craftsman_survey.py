import uuid
from django.test import TestCase, Client, override_settings
from django.contrib.auth import get_user_model
from django.urls import reverse
from store.models import CraftsmanSurvey, CatalogueProduct

@override_settings(LIMONA_DEV_MODE=False)
class CraftsmanSurveyTests(TestCase):
    def setUp(self):
        self.invite = CraftsmanSurvey.objects.create()
        self.url = reverse("craftsman_survey", kwargs={"token":self.invite.token})

    def test_private_link_and_submission(self):
        response = self.client.get(self.url)
        self.assertContains(response, "სახურავის კეხი")
        self.assertEqual(response.headers["X-Robots-Tag"],"noindex, nofollow")
        self.assertEqual(self.client.get("/survey/"+str(uuid.uuid4())+"/").status_code,404)
        self.assertRedirects(self.client.post(self.url, {"ridge":"on","ridge_meter":"12.50","ridge_note":"20 სმ"}), self.url)
        self.invite.refresh_from_db()
        self.assertIsNotNone(self.invite.submitted_at)
        self.assertEqual(self.invite.answers["products"][0]["meter"],"12.50")
        self.assertEqual(self.invite.answers["products"][0]["piece"],"")
        self.assertContains(self.client.get(self.url),"გმადლობთ")
        self.client.post(self.url,{"pipe":"on","pipe_piece":"5"})
        self.invite.refresh_from_db()
        self.assertEqual(self.invite.answers["products"][0]["key"],"ridge")
        self.assertFalse(CatalogueProduct.objects.exists())

    def test_invalid_and_csrf(self):
        for data in ({},{"ridge":"on","ridge_meter":"-1"},{"ridge":"on","ridge_piece":"abc"}):
            self.assertEqual(self.client.post(self.url,data).status_code,200)
        self.invite.refresh_from_db()
        self.assertIsNone(self.invite.submitted_at)
        self.assertEqual(Client(enforce_csrf_checks=True).post(self.url,{"ridge":"on"}).status_code,403)

    def test_admin_link_and_disabled(self):
        self.assertEqual(self.client.get("/admin/store/craftsmansurvey/").status_code,302)
        self.client.force_login(get_user_model().objects.create_superuser("surveyadmin",password="test-pass"))
        self.assertContains(self.client.get("/admin/store/craftsmansurvey/"),str(self.invite.token))
        self.invite.active=False
        self.invite.save()
        self.assertEqual(self.client.get(self.url).status_code,404)

    def test_admin_import_is_explicit_private_and_idempotent(self):
        self.client.post(self.url, {"ridge":"on", "ridge_meter":"12.50", "gutter":"on"})
        self.assertFalse(CatalogueProduct.objects.exists())
        self.client.force_login(get_user_model().objects.create_superuser("importadmin",password="test-pass"))
        url = "/admin/store/craftsmansurvey/"
        data = {"action":"create_catalogue_drafts", "_selected_action":str(self.invite.pk)}
        self.assertEqual(self.client.post(url, data).status_code, 302)
        self.assertEqual(CatalogueProduct.objects.count(), 2)
        ridge = CatalogueProduct.objects.get(slug="ridge")
        self.assertEqual(ridge.name_en, "Roof ridge flashing")
        self.assertTrue(all((ridge.description_ka, ridge.description_ru, ridge.description_en)))
        self.assertIsNone(ridge.price_per_meter)
        self.assertIsNone(ridge.price_per_piece)
        self.assertFalse(ridge.published)
        self.assertIsNone(ridge.price)
        ridge.name_en = "Reviewed title"
        ridge.save()
        self.client.post(url, data)
        self.assertEqual(CatalogueProduct.objects.count(), 2)
        ridge.refresh_from_db()
        self.assertEqual(ridge.name_en, "Reviewed title")
        self.assertEqual(self.client.get("/products/ridge/").status_code, 404)

    def test_server_autosave_restores_incomplete_and_admin_can_read(self):
        url = reverse("craftsman_survey_draft", kwargs={"token":self.invite.token})
        writer = str(uuid.uuid4())
        data = {"revision":0,"writer":writer,"ridge":"on","ridge_meter":"12,","notes":"დასაზუსტებელი"}
        result = self.client.post(url,data)
        self.assertEqual(result.status_code,200)
        self.assertEqual(result.json()["revision"],1)
        self.invite.refresh_from_db()
        self.assertIsNone(self.invite.submitted_at)
        self.assertEqual(self.invite.draft["values"]["ridge_meter"],"12,")
        self.assertIsNotNone(self.invite.draft_saved_at)
        self.assertContains(Client().get(self.url),'value="12,"')
        self.assertEqual(self.client.post(url,data).status_code,409)
        self.assertEqual(self.client.post(url,{**data,"revision":1,"ridge_meter":"15"}).status_code,200)
        admin = Client()
        admin.force_login(get_user_model().objects.create_superuser("draftadmin",password="test-pass"))
        self.assertContains(admin.get(f"/admin/store/craftsmansurvey/{self.invite.pk}/change/"),"15 ₾")
        self.assertFalse(CatalogueProduct.objects.exists())
        self.assertEqual(Client(enforce_csrf_checks=True).post(url,data).status_code,403)
        self.assertRedirects(self.client.post(self.url,{"ridge":"on","ridge_meter":"15"}),self.url)
        self.invite.refresh_from_db()
        self.assertEqual(self.invite.draft,{})
        self.assertEqual(self.invite.answers["products"][0]["meter"],"15")
        self.assertEqual(self.client.post(url,{**data,"revision":2}).status_code,409)
