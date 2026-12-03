from django.shortcuts import render
from django.views.decorators.http import require_safe


DEMO_MENU = (
    {"name": "Борщ со сметаной", "category": "Супы", "price": 95},
    {"name": "Гречка с куриной котлетой", "category": "Горячее", "price": 175},
    {"name": "Салат из свежих овощей", "category": "Салаты", "price": 85},
    {"name": "Морс ягодный", "category": "Напитки", "price": 55},
)


@require_safe
def home(request):
    return render(request, "sales/home.html", {"menu_items": DEMO_MENU})
