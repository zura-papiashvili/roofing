from django.db import migrations, models
import django.db.models.deletion
import django.core.validators


class Migration(migrations.Migration):
    dependencies = [("store", "0003_order_access_key")]
    operations = [
        migrations.CreateModel(
            name="CatalogueCategory",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("slug", models.SlugField(unique=True, verbose_name="მისამართი")),
                ("name_ka", models.CharField(max_length=160, verbose_name="სახელი (KA)")),
                ("name_ru", models.CharField(max_length=160, verbose_name="სახელი (RU)")),
                ("name_en", models.CharField(max_length=160, verbose_name="სახელი (EN)")),
                ("position", models.PositiveIntegerField(default=0, verbose_name="რიგი")),
                ("active", models.BooleanField(default=True, verbose_name="აქტიური")),
            ],
            options={"ordering": ["position", "id"], "verbose_name": "კატეგორია", "verbose_name_plural": "კატეგორიები"},
        ),
        migrations.CreateModel(
            name="CatalogueProduct",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("slug", models.SlugField(unique=True, verbose_name="მისამართი (ლათინურად)")),
                ("name_ka", models.CharField(max_length=160, verbose_name="სახელი (KA)")),
                ("name_ru", models.CharField(max_length=160, verbose_name="სახელი (RU)")),
                ("name_en", models.CharField(max_length=160, verbose_name="სახელი (EN)")),
                ("description_ka", models.TextField(verbose_name="აღწერა (KA)")),
                ("description_ru", models.TextField(verbose_name="აღწერა (RU)")),
                ("description_en", models.TextField(verbose_name="აღწერა (EN)")),
                ("material", models.CharField(blank=True, max_length=160, verbose_name="მასალა / Material")),
                ("dimensions", models.CharField(blank=True, max_length=160, verbose_name="ზომები / Dimensions")),
                ("thickness", models.CharField(blank=True, max_length=100, verbose_name="სისქე / Thickness")),
                ("colors", models.CharField(blank=True, max_length=160, verbose_name="ფერები / Colors")),
                ("image_url", models.URLField(blank=True, max_length=500, verbose_name="ფოტოს HTTPS ბმული")),
                ("price", models.DecimalField(blank=True, null=True, max_digits=10, decimal_places=2, validators=[django.core.validators.MinValueValidator(0)], verbose_name="ფასი GEL")),
                ("featured", models.BooleanField(default=False, verbose_name="მთავარ გვერდზე")),
                ("published", models.BooleanField(default=False, verbose_name="გამოქვეყნებული")),
                ("position", models.PositiveIntegerField(default=0, verbose_name="რიგი")),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("category", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="store.cataloguecategory", verbose_name="კატეგორია")),
            ],
            options={"ordering": ["position", "id"], "verbose_name": "პროდუქტი", "verbose_name_plural": "პროდუქტები"},
        ),
    ]
