from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("contracts", "0012_customerprofile")]
    operations = [
        migrations.AddField(model_name="customerprofile", name="business_type", field=models.CharField("业务类型", max_length=30, blank=True)),
        migrations.AddField(model_name="customerprofile", name="customs_declared", field=models.BooleanField("是否报关", null=True, blank=True)),
    ]
