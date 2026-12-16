from django.test import SimpleTestCase
from django.core.exceptions import ImproperlyConfigured
from roofing.database_identity import validate_database_url


class DatabaseIdentityTests(SimpleTestCase):
    def test_accepts_only_limona_target(self):
        url = "postgresql://postgres.uzefratcwimhueeytfko:example@aws-0-eu-central-1.pooler.supabase.com:5432/limona"
        self.assertEqual(validate_database_url(url)["database_name"], "limona")

    def test_rejects_other_databases_roles_and_hosts(self):
        url = "postgresql://postgres.uzefratcwimhueeytfko:example@aws-0-eu-central-1.pooler.supabase.com:5432/limona"
        for invalid in (url.replace("/limona", "/leline"), url.replace("/limona", "/postgres"), url.replace("postgres.", "other_role."),
                        url.replace("aws-0-eu-central-1", "aws-0-us-east-1"), url.replace(":5432", ":6543"),
                        "sqlite:///db.sqlite3"):
            with self.assertRaises(ImproperlyConfigured):
                validate_database_url(invalid)
