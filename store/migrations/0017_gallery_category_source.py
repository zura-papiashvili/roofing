from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("store", "0016_workshop_order")]
    operations = [
        migrations.AddField(model_name="cataloguecategory", name="description_ka", field=models.TextField("აღწერა (KA)", blank=True)),
        migrations.AddField(model_name="cataloguecategory", name="description_ru", field=models.TextField("აღწერა (RU)", blank=True)),
        migrations.AddField(model_name="cataloguecategory", name="description_en", field=models.TextField("აღწერა (EN)", blank=True)),
        migrations.AddField(model_name="dailypublicevent", name="source", field=models.CharField("წყარო", max_length=16, default="unknown", choices=[("unknown","უცნობი / ძველი მონაცემები"),("direct","პირდაპირი"),("google","Google"),("google_ads","Google Ads"),("facebook","Facebook"),("meta_ads","Meta Ads"),("instagram","Instagram"),("bing","Bing"),("referral","სხვა საიტი"),("other","სხვა კამპანია")])),
        migrations.RemoveConstraint(model_name="dailypublicevent", name="limona_daily_public_event_unique"),
        migrations.AddConstraint(model_name="dailypublicevent", constraint=models.UniqueConstraint(fields=("day","event","page","language","source"), name="limona_daily_event_source_unique")),
        migrations.CreateModel(name="CataloguePhoto", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("photo_data", models.BinaryField(default=bytes, editable=False)),
            ("position", models.PositiveIntegerField("რიგი", default=0)),
            ("alt_ka", models.CharField("აღწერა (KA)", max_length=160, blank=True)),
            ("alt_ru", models.CharField("აღწერა (RU)", max_length=160, blank=True)),
            ("alt_en", models.CharField("აღწერა (EN)", max_length=160, blank=True)),
            ("product", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="gallery", to="store.catalogueproduct", verbose_name="პროდუქტი")),
        ], options={"ordering":["position","id"],"verbose_name":"პროდუქტის დამატებითი ფოტო","verbose_name_plural":"პროდუქტის დამატებითი ფოტოები"}),
    ]
