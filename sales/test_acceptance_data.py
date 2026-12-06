from decimal import Decimal
from io import StringIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase, override_settings

from .models import CanteenSettings, Feedback, Product, Sale, StockBalance, StockMovement


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class AcceptanceFixtureTests(TestCase):
    def test_seed_acceptance_is_repeatable_without_resetting_prices_or_settings(self):
        passwords = {
            "CANTEEN_DEMO_ADMIN_PASSWORD": "test-admin-only-password",
            "CANTEEN_DEMO_MANAGER_PASSWORD": "test-manager-only-password",
            "CANTEEN_DEMO_CASHIER_PASSWORD": "test-cashier-only-password",
        }
        with patch.dict("os.environ", passwords):
            call_command("seed_acceptance", stdout=StringIO())
        Product.objects.filter(name="Борщ со сметаной").update(price=Decimal("99.00"))
        CanteenSettings.objects.filter(pk=1).update(working_hours="Учебные часы изменены")
        call_command("seed_acceptance", stdout=StringIO())

        self.assertEqual(get_user_model().objects.count(), 3)
        self.assertEqual(Sale.objects.count(), 2)
        self.assertEqual(sum(sale.total for sale in Sale.objects.all()), Decimal("245.00"))
        self.assertEqual(StockMovement.objects.count(), 4)
        self.assertEqual(Feedback.objects.count(), 1)
        self.assertEqual(
            dict(StockBalance.objects.values_list("product__name", "quantity")),
            {"Борщ со сметаной": 6, "Морс ягодный": 9},
        )
        self.assertEqual(Product.objects.get(name="Борщ со сметаной").price, Decimal("99.00"))
        self.assertEqual(CanteenSettings.objects.get(pk=1).working_hours, "Учебные часы изменены")
