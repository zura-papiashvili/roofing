from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [("store", "0009_initial_craftsman_survey")]
    operations = [
        migrations.CreateModel(
            name="DailyPublicEvent",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("day", models.DateField("თარიღი")),
                ("event", models.CharField("მოქმედება", max_length=20)),
                ("page", models.CharField("გვერდი", max_length=12)),
                ("language", models.CharField("ენა", max_length=2)),
                ("count", models.PositiveBigIntegerField("რაოდენობა", default=0)),
            ],
            options={"ordering": ["-day", "event", "page", "language"], "verbose_name": "ვიზიტის სტატისტიკა", "verbose_name_plural": "ვიზიტების სტატისტიკა"},
        ),
        migrations.AddConstraint(model_name="dailypublicevent", constraint=models.UniqueConstraint(fields=("day", "event", "page", "language"), name="limona_daily_public_event_unique")),
    ]
