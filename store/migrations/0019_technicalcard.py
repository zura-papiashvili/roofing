from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("store", "0018_prospect")]
    operations = [
        migrations.CreateModel(name="TechnicalCard", fields=[
            ("product", models.OneToOneField(on_delete=models.CASCADE, primary_key=True, serialize=False, to="store.catalogueproduct")),
            ("draft", models.JSONField(default=list)),
            ("revision", models.PositiveIntegerField(default=0)),
            ("approved", models.JSONField(default=list)),
            ("approved_revision", models.PositiveIntegerField(default=0)),
            ("photo", models.BinaryField(default=bytes, blank=True)),
            ("updated", models.DateTimeField(auto_now=True)),
        ]),
    ]
