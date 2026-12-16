from django.db import migrations, models
import django.db.models.deletion
import django.core.validators

class Migration(migrations.Migration):
    dependencies = [("store", "0004_manufacturing_catalogue")]
    operations = [
        migrations.CreateModel(
            name="QuoteRequest",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("product_name", models.CharField(blank=True, max_length=160, verbose_name="პროდუქტის დასახელება")),
                ("customer_name", models.CharField(max_length=100, verbose_name="სახელი")),
                ("phone", models.CharField(max_length=32, verbose_name="ტელეფონი")),
                ("dimensions", models.CharField(blank=True, max_length=200, verbose_name="ზომები")),
                ("quantity", models.PositiveIntegerField(default=1, verbose_name="რაოდენობა")),
                ("material", models.CharField(blank=True, max_length=160, verbose_name="მასალა")),
                ("thickness", models.CharField(blank=True, max_length=100, verbose_name="სისქე")),
                ("color", models.CharField(blank=True, max_length=100, verbose_name="ფერი")),
                ("details", models.TextField(blank=True, max_length=2000, verbose_name="დამატებითი ინფორმაცია")),
                ("locale", models.CharField(max_length=2, verbose_name="ენა")),
                ("status", models.CharField(max_length=12, choices=[("new","ახალი"),("contacted","დაკავშირებული"),("quoted","ფასი შეთავაზებულია"),("accepted","მიღებული"),("closed","დახურული")], default="new", verbose_name="სტატუსი")),
                ("quoted_price", models.DecimalField(blank=True, null=True, max_digits=12, decimal_places=2, validators=[django.core.validators.MinValueValidator(0)], verbose_name="შეთავაზებული ფასი GEL")),
                ("staff_note", models.TextField(blank=True, verbose_name="შიდა შენიშვნა")),
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="მიღებულია")),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("product", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, to="store.catalogueproduct", verbose_name="პროდუქტი")),
            ],
            options={"ordering":["-created_at","-id"],"verbose_name":"ფასის მოთხოვნა","verbose_name_plural":"ფასის მოთხოვნები"},
        ),
    ]
