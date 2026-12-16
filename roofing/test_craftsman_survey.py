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
