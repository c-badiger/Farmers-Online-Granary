"""
Data migration: reclassify 'grains' products as 'cereals'.

Rationale: The old 'grains' category maps cleanly to the new 'cereals'
category.  Products stored with category='vegetables' (or any other retired
value) are NOT touched here; they remain in the database with their original
value and will show a warning in the farmer's edit form until the farmer
manually selects a supported category.

Reverse migration: restores 'cereals' (that were previously 'grains') back
to 'grains'.  This does not affect records that were originally stored as
'cereals' by another means — there were none at the time of this migration.
"""

from django.db import migrations


def reclassify_grains_to_cereals(apps, schema_editor):
    Product = apps.get_model("products", "Product")
    Product.objects.filter(category="grains").update(category="cereals")


def reverse_cereals_to_grains(apps, schema_editor):
    Product = apps.get_model("products", "Product")
    # Only reverse products that were 'grains' before this migration ran.
    # Because 'cereals' did not exist before, every 'cereals' row was a 'grains'
    # row that we migrated forward, so reversing all is safe.
    Product.objects.filter(category="cereals").update(category="grains")


class Migration(migrations.Migration):

    dependencies = [
        ("products", "0002_restrict_categories_to_pulses_millets_cereals"),
    ]

    operations = [
        migrations.RunPython(
            reclassify_grains_to_cereals,
            reverse_code=reverse_cereals_to_grains,
        ),
    ]
