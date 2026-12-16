from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [("store", "0007_admin_setup_use")]
    operations = [
        migrations.AddField(model_name="craftsmansurvey", name="draft", field=models.JSONField(blank=True, default=dict, editable=False)),
        migrations.AddField(model_name="craftsmansurvey", name="draft_revision", field=models.PositiveIntegerField(default=0, editable=False)),
        migrations.AddField(model_name="craftsmansurvey", name="draft_saved_at", field=models.DateTimeField(blank=True, editable=False, null=True)),
    ]
