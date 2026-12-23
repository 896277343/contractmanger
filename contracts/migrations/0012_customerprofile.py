from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("contracts", "0011_alter_material_position_alter_outbounditem_position_and_more")]

    operations = [
        migrations.CreateModel(
            name="CustomerProfile",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name_key", models.CharField(max_length=200, unique=True)),
                ("customer_name", models.CharField(max_length=200, verbose_name="客户公司名称")),
                ("customer_category", models.CharField(blank=True, max_length=100, verbose_name="客户类别")),
                ("inquiry_source", models.CharField(blank=True, max_length=100, verbose_name="询盘来源")),
                ("country", models.CharField(blank=True, max_length=100, verbose_name="国家/地区")),
                ("industry", models.CharField(blank=True, max_length=100, verbose_name="行业")),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
        ),
    ]
