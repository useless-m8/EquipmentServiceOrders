from django.db import migrations
from django.utils.text import slugify
from unidecode import unidecode


def populate(apps, schema_editor):
    Equipment = apps.get_model("equipment", "Equipment")
    for item in Equipment.objects.using(schema_editor.connection.alias).all():
        item.slug = (
            f"{slugify(unidecode(item.name))[:180] or 'equipment'}-{item.pk}"
        )
        item.save(update_fields=["slug"])


class Migration(migrations.Migration):
    dependencies = [("equipment", "0002_equipment_details")]
    operations = [migrations.RunPython(populate, migrations.RunPython.noop)]
