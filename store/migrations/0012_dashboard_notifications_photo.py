from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [("store", "0011_configurator_crm")]
    operations = [
        migrations.AddField(model_name="catalogueproduct", name="photo_data", field=models.BinaryField(blank=True, default=bytes, editable=False)),
        migrations.AddField(model_name="quoterequest", name="telegram_sent_at", field=models.DateTimeField("Telegram გაგზავნილია", null=True, blank=True, editable=False)),
    ]
