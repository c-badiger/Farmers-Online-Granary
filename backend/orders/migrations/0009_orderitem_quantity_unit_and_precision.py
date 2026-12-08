from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("orders", "0008_paymentrefund_and_more"),
        ("products", "0005_alter_product_quantity_precision"),
    ]

    operations = [
        migrations.AddField(
            model_name="orderitem",
            name="quantity_unit",
            field=models.CharField(blank=True, max_length=20, null=True),
        ),
        migrations.AlterField(
            model_name="orderitem",
            name="quantity",
            field=models.DecimalField(decimal_places=3, max_digits=11),
        ),
    ]
