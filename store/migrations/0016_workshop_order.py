from django.db import migrations, models
import django.db.models.deletion
import django.core.validators

class Migration(migrations.Migration):
    dependencies = [("store", "0015_mcp_write")]
    operations = [
        migrations.CreateModel(name="WorkshopOrder", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("customer_name", models.CharField(max_length=100, verbose_name="კლიენტი")),
            ("phone", models.CharField(blank=True, max_length=32, verbose_name="ტელეფონი")),
            ("specification", models.TextField(max_length=4000, verbose_name="ნაწარმი, ზომები და რაოდენობა")),
            ("status", models.CharField(choices=[("new","მიღებულია"),("in_progress","მზადდება"),("ready","მზადაა"),("delivered","ჩაბარებულია"),("cancelled","გაუქმებულია")], default="new", max_length=16, verbose_name="სტატუსი")),
            ("due_date", models.DateField(blank=True, null=True, verbose_name="შესრულების ვადა")),
            ("total", models.DecimalField(blank=True, null=True, max_digits=12, decimal_places=2, validators=[django.core.validators.MinValueValidator(0)], verbose_name="შეთანხმებული ფასი (₾)")),
            ("paid", models.DecimalField(default=0, max_digits=12, decimal_places=2, validators=[django.core.validators.MinValueValidator(0)], verbose_name="გადახდილია (₾)")),
            ("cost", models.DecimalField(blank=True, null=True, max_digits=12, decimal_places=2, validators=[django.core.validators.MinValueValidator(0)], verbose_name="თვითღირებულება (₾)")),
            ("note", models.TextField(blank=True, verbose_name="შიდა შენიშვნა")),
            ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="შექმნილია")),
            ("updated_at", models.DateTimeField(auto_now=True)),
            ("quote", models.OneToOneField(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to="store.quoterequest", verbose_name="ფასის მოთხოვნა")),
        ], options={"ordering":["-created_at","-id"],"verbose_name":"საწარმოს შეკვეთა","verbose_name_plural":"საწარმოს შეკვეთები"}),
    ]
