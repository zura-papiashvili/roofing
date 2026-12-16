from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [("store", "0006_craftsman_survey")]
    operations = [migrations.CreateModel(
        name="AdminSetupUse",
        fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("digest", models.CharField(max_length=64, unique=True)),
            ("used_at", models.DateTimeField(auto_now_add=True)),
        ],
    )]
