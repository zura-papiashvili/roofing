from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies = [("store", "0013_local_visit_prices"), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.CreateModel(name="McpGrant", fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("client_digest",models.CharField(max_length=64)),
            ("redirect_uri",models.CharField(max_length=500)),
            ("challenge",models.CharField(max_length=43)),
            ("code_digest",models.CharField(max_length=64,unique=True)),
            ("code_expires",models.DateTimeField()),
            ("code_used",models.BooleanField(default=False)),
            ("access_digest",models.CharField(max_length=64,unique=True,null=True,blank=True)),
            ("access_expires",models.DateTimeField(null=True,blank=True)),
            ("refresh_digest",models.CharField(max_length=64,unique=True,null=True,blank=True)),
            ("refresh_expires",models.DateTimeField(null=True,blank=True)),
            ("revoked",models.BooleanField(default=False)),
            ("created_at",models.DateTimeField(auto_now_add=True)),
            ("user",models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=django.db.models.deletion.CASCADE)),
        ],options={"verbose_name":"MCP წვდომა","verbose_name_plural":"MCP წვდომები","ordering":["-created_at"]}),
    ]
