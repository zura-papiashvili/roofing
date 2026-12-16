from django.db import migrations, models
import django.db.models.deletion
from django.conf import settings

class Migration(migrations.Migration):
    dependencies = [("store", "0010_daily_public_event"), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.AddField(model_name="catalogueproduct", name="profile", field=models.CharField("დეტალის ფორმა", max_length=12, blank=True, choices=[("", "კონფიგურატორის გარეშე"), ("flat","ბრტყელი"), ("l","L ფორმა"), ("u","U ფორმა"), ("z","Z ფორმა"), ("ridge","ქედი")], default="")),
        migrations.AddField(model_name="catalogueproduct", name="dimension_limits", field=models.JSONField("ზომების დიაპაზონი (მმ)", default=dict, blank=True)),
        migrations.AddField(model_name="quoterequest", name="configuration", field=models.JSONField("კონფიგურაცია", default=dict, blank=True)),
        migrations.AddField(model_name="quoterequest", name="follow_up", field=models.DateField("შემდეგი დაკავშირება", null=True, blank=True)),
        migrations.AddField(model_name="quoterequest", name="assigned_to", field=models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=django.db.models.deletion.SET_NULL, limit_choices_to={"is_staff": True}, verbose_name="პასუხისმგებელი")),
        migrations.CreateModel(name="Customer", fields=[
            ("id",models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("phone_key",models.CharField("ტელეფონის იდენტიფიკატორი",max_length=16,unique=True)),
            ("name",models.CharField("სახელი",max_length=100)),
            ("phone",models.CharField("ტელეფონი",max_length=32)),
            ("created_at",models.DateTimeField(auto_now_add=True)),
        ],options={"ordering":["name","id"],"verbose_name":"კლიენტი","verbose_name_plural":"კლიენტები"}),
        migrations.AddField(model_name="quoterequest", name="customer", field=models.ForeignKey("store.customer", null=True, blank=True, on_delete=django.db.models.deletion.SET_NULL, related_name="requests", verbose_name="კლიენტი")),
    ]
