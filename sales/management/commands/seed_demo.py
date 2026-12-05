from django.core.management.base import BaseCommand
from django.db import transaction

from sales.demo_data import DEMO_MENU
from sales.models import Category, Product


class Command(BaseCommand):
    help = "Добавляет позиции учебного меню ООО «А»."

    @transaction.atomic
    def handle(self, *args, **options):
        added = 0
        for item in DEMO_MENU:
            category, _ = Category.objects.get_or_create(name=item["category"])
            _, created = Product.objects.get_or_create(
                category=category, name=item["name"], defaults={"price": item["price"]}
            )
            added += int(created)

        self.stdout.write(f"Новых позиций меню: {added}.")
