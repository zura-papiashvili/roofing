from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies = [("store","0014_mcp_grant")]
    operations = [
        migrations.AddField(model_name="mcpgrant",name="scopes",field=models.CharField(max_length=64,default="mcp:read")),
        migrations.CreateModel(name="McpWriteAudit",fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("tool",models.CharField(max_length=64)),
            ("target",models.CharField(max_length=128,blank=True)),
            ("created_at",models.DateTimeField(auto_now_add=True)),
            ("grant",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to="store.mcpgrant")),
        ],options={"ordering":["-created_at"],"verbose_name":"MCP ცვლილება","verbose_name_plural":"MCP ცვლილებების ისტორია"}),
    ]
