import hashlib
import os
import time
from unittest.mock import patch
from django.test import TestCase, Client, override_settings
from django.contrib.auth import get_user_model
from store.models import AdminSetupUse

@override_settings(LIMONA_DEV_MODE=False)
class AdminSetupTests(TestCase):
    def setUp(self):
        self.token = "test-token-long-enough"
        self.digest = hashlib.sha256(self.token.encode()).hexdigest()
        self.env = patch.dict(os.environ, {"LIMONA_ADMIN_SETUP":self.digest+":"+str(int(time.time())+3600)})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.url = "/admin/setup/"
        self.data = {"token":self.token,"password":"A-long!test-password-9382","confirm":"A-long!test-password-9382"}

    def test_create_and_consume(self):
        self.assertEqual(self.client.get(self.url).status_code,200)
        self.assertEqual(self.client.get(self.url).headers['Referrer-Policy'], 'same-origin')
        self.assertContains(self.client.get(self.url), 'name="referrer" content="same-origin"')
        self.assertContains(self.client.post(self.url,{**self.data,"token":"bad"}),"უსაფრთხოების კოდი არასწორია")
        self.assertContains(self.client.get(self.url), 'name="token"')
        self.assertContains(self.client.post(self.url,{**self.data,"token":""}),"უსაფრთხოების კოდი არასწორია")
        self.assertEqual(self.client.post(self.url,{**self.data,"confirm":"wrong"}).status_code,200)
        self.assertFalse(get_user_model().objects.filter(username="admin").exists())
        self.assertContains(self.client.post(self.url,self.data),"პაროლი დაყენებულია")
        user = get_user_model().objects.get(username="admin")
        self.assertTrue(user.is_superuser and user.is_staff and user.check_password(self.data["password"]))
        self.assertEqual(AdminSetupUse.objects.count(),1)
        self.assertEqual(self.client.post(self.url,self.data).status_code,404)

    def test_eight_character_password(self):
        short = {"token":self.token,"password":"Y6!qR2z","confirm":"Y6!qR2z"}
        self.assertEqual(self.client.post(self.url,short).status_code,200)
        self.assertFalse(get_user_model().objects.filter(username="admin").exists())
        valid = {"token":self.token,"password":"Y6!qR2zx","confirm":"Y6!qR2zx"}
        self.assertContains(self.client.post(self.url,valid),"პაროლი დაყენებულია")
        self.assertTrue(get_user_model().objects.get(username="admin").check_password(valid["password"]))

    def test_existing_admin_reset(self):
        user = get_user_model().objects.create_superuser(username="admin",password="old")
        self.assertContains(self.client.post(self.url,self.data),"პაროლი დაყენებულია")
        user.refresh_from_db()
        self.assertTrue(user.check_password(self.data["password"]))

    def test_no_elevation_and_csrf(self):
        get_user_model().objects.create_user(username="admin",password="old")
        self.assertContains(self.client.post(self.url,self.data),"უფლებები არ შეიცვალა")
        self.assertFalse(AdminSetupUse.objects.exists())
        self.assertEqual(Client(enforce_csrf_checks=True).post(self.url,self.data).status_code,403)

    def test_expired_and_disabled(self):
        with patch.dict(os.environ,{"LIMONA_ADMIN_SETUP":self.digest+":1"}):
            self.assertEqual(self.client.get(self.url).status_code,404)
        with patch.dict(os.environ,{"LIMONA_ADMIN_SETUP":""}):
            self.assertEqual(self.client.get(self.url).status_code,404)
