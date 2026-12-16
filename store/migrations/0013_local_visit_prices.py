from django.db import migrations, models
import django.core.validators

class Migration(migrations.Migration):
    dependencies = [("store", "0012_dashboard_notifications_photo")]
    operations = [
        migrations.AddField(model_name="catalogueproduct", name="price_per_meter", field=models.DecimalField("ფასი მეტრზე (₾)", max_digits=10, decimal_places=2, blank=True, null=True, validators=[django.core.validators.MinValueValidator(0)])),
        migrations.AddField(model_name="catalogueproduct", name="price_per_piece", field=models.DecimalField("ფასი ცალზე (₾)", max_digits=10, decimal_places=2, blank=True, null=True, validators=[django.core.validators.MinValueValidator(0)])),
        migrations.CreateModel(name="WorkshopVisit", fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("source",models.CharField("საიდან გაიგო ჩვენზე",max_length=16,choices=[("google","Google"),("facebook","Facebook"),("referral","რეკომენდაცია"),("passing","გზად გამოიარა"),("returning","განმეორებითი კლიენტი"),("other","სხვა"),("unknown","უცნობია")],default="unknown")),
            ("ordered",models.BooleanField("შეუკვეთა",default=False)),
            ("created_at",models.DateTimeField("ვიზიტის თარიღი",auto_now_add=True)),
        ],options={"ordering":["-created_at","-id"],"verbose_name":"ადგილზე ვიზიტი","verbose_name_plural":"ადგილზე ვიზიტები"}),
    ]
