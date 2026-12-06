from .models import CanteenSettings


def canteen_settings(request):
    settings = CanteenSettings.objects.first() or CanteenSettings()
    return {"canteen_settings": settings}
