from uuid import NAMESPACE_URL, uuid5

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from sales.management.commands.seed_demo_users import DEMO_ACCOUNTS
from sales.models import CanteenSettings, Feedback, Product, Sale, StockMovement
from sales.roles import CASHIER, MANAGER
from sales.services import receive_stock, register_sale


DEMO_OPERATIONS = (
    ("borscht", "Супы", "Борщ со сметаной", 8, 2),
    ("berry-drink", "Напитки", "Морс ягодный", 10, 1),
)


def operation_key(operation, dish):
    return uuid5(NAMESPACE_URL, f"canteen-sales-7353470/acceptance/{operation}/{dish}")


class Command(BaseCommand):
    help = "Наполняет учебную базу данными для сквозной проверки."

    @transaction.atomic
    def handle(self, *args, **options):
        CanteenSettings.objects.get_or_create(pk=1, defaults={
            "working_hours": "По будням с 09:00 до 16:00",
        })
        # Строка настроек сериализует повторный запуск команды на PostgreSQL.
        CanteenSettings.objects.select_for_update().get(pk=1)
        call_command("seed_demo", stdout=self.stdout)
        call_command("seed_demo_users", stdout=self.stdout)
        users = get_user_model().objects
        manager = users.get(username=DEMO_ACCOUNTS[MANAGER][0])
        cashier = users.get(username=DEMO_ACCOUNTS[CASHIER][0])

        try:
            for code, category, dish, received, sold in DEMO_OPERATIONS:
                product = Product.objects.get(category__name=category, name=dish)
                receipt_id = operation_key("receipt", code)
                if not StockMovement.objects.filter(request_id=receipt_id).exists():
                    receive_stock(
                        request_id=receipt_id, product_id=product.pk, quantity=received, employee=manager,
                    )
                sale_id = operation_key("sale", code)
                if not Sale.objects.filter(request_id=sale_id).exists():
                    register_sale(
                        request_id=sale_id, product_id=product.pk, quantity=sold, cashier=cashier,
                    )
        except (Product.DoesNotExist, ValidationError) as error:
            raise CommandError("Не удалось создать учебные продажи и поступления.") from error

        Feedback.objects.get_or_create(
            name="Учебный посетитель", message="Подскажите, где посмотреть цены на напитки."
        )
        self.stdout.write(self.style.SUCCESS("Учебный сценарий проверок готов."))
