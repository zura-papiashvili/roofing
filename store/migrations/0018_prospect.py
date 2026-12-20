from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("store", "0017_gallery_category_source")]
    operations = [
        migrations.CreateModel(
            name="Prospect",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("company", models.CharField("კომპანია / დამკვეთი", max_length=200)),
                ("project", models.CharField("პროექტი", max_length=250, blank=True)),
                ("category", models.CharField("კლიენტის ტიპი", max_length=20, choices=[("contractor", "კონტრაქტორი"), ("roofer", "გადახურვის კომპანია / ხელოსანი"), ("developer", "დეველოპერი"), ("retailer", "მაღაზია / დისტრიბუტორი"), ("owner", "დამკვეთი"), ("other", "სხვა")], default="other")),
                ("source", models.CharField("წყარო", max_length=20, choices=[("state_tender", "სახელმწიფო ტენდერი"), ("private_tender", "კერძო ტენდერი"), ("permit", "მშენებლობის ნებართვა"), ("project", "მშენებარე პროექტი"), ("directory", "ბიზნეს კატალოგი"), ("referral", "რეკომენდაცია"), ("other", "სხვა")], default="other")),
                ("source_reference", models.CharField("ტენდერის / ნებართვის ნომერი", max_length=120, blank=True)),
                ("source_url", models.URLField("წყაროს ბმული", max_length=1000, blank=True)),
                ("source_date", models.DateField("წყაროს თარიღი", null=True, blank=True)),
                ("location", models.CharField("ქალაქი / ობიექტის მისამართი", max_length=250, blank=True)),
                ("stage", models.CharField("მშენებლობის ეტაპი", max_length=20, choices=[("unknown", "უცნობია"), ("planned", "დაგეგმილი"), ("construction", "მშენებარე"), ("roofing", "გადახურვის ეტაპი"), ("completed", "დასრულებული")], default="unknown")),
                ("contact_name", models.CharField("საკონტაქტო პირი", max_length=150, blank=True)),
                ("phone", models.CharField("ტელეფონი", max_length=50, blank=True)),
                ("email", models.EmailField("ელფოსტა", blank=True)),
                ("website", models.URLField("ვებგვერდი", max_length=500, blank=True)),
                ("needs", models.TextField("სავარაუდოდ საჭირო პროდუქცია", blank=True)),
                ("priority", models.CharField("პრიორიტეტი", max_length=10, choices=[("high", "მაღალი"), ("medium", "საშუალო"), ("low", "დაბალი")], default="medium")),
                ("status", models.CharField("სტატუსი", max_length=20, choices=[("new", "ახალი"), ("qualified", "შესაბამისი"), ("contacted", "დაკავშირებული"), ("quoted", "შეთავაზება გაგზავნილია"), ("won", "შეკვეთად გადაიქცა"), ("lost", "დახურული")], default="new")),
                ("follow_up", models.DateField("შემდეგი დაკავშირება", null=True, blank=True)),
                ("deadline", models.DateField("ტენდერის / პროექტის ვადა", null=True, blank=True)),
                ("notes", models.TextField("შიდა შენიშვნები", blank=True)),
                ("created_at", models.DateTimeField("დამატებულია", auto_now_add=True)),
                ("updated_at", models.DateTimeField("განახლებულია", auto_now=True)),
            ],
            options={"verbose_name": "პოტენციური კლიენტი", "verbose_name_plural": "პოტენციური კლიენტები", "ordering": ["-created_at", "-id"], "constraints": [models.UniqueConstraint(fields=("source", "source_reference", "company"), condition=~models.Q(source_reference=""), name="limona_prospect_source_ref_company")]},
        ),
    ]
