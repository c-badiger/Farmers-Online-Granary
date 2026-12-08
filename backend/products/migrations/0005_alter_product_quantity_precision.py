from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("products", "0004_qualityreport_qualityreportimage_qualityreview"),
    ]

    operations = [
        migrations.AlterField(
            model_name="product",
            name="quantity",
            field=models.DecimalField(decimal_places=3, max_digits=11),
        ),
    ]
