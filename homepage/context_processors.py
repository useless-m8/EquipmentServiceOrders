from equipment.models import Equipment


def service_summary(request):
    return {"service_equipment_count": Equipment.objects.count()}
