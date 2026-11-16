from django.db import migrations


def forwards(apps, schema_editor):
    Booking = apps.get_model("bookings", "Booking")
    rows = Booking.objects.using(schema_editor.connection.alias)
    rows.filter(is_cancelled=True).update(status="cancelled")
    rows.filter(is_cancelled=False).update(status="active")


def backwards(apps, schema_editor):
    Booking = apps.get_model("bookings", "Booking")
    rows = Booking.objects.using(schema_editor.connection.alias)
    rows.update(is_cancelled=False)
    rows.filter(status="cancelled").update(is_cancelled=True)


class Migration(migrations.Migration):
    dependencies = [("bookings", "0002_add_status")]
    operations = [migrations.RunPython(forwards, backwards)]
