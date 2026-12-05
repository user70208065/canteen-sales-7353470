from django.db import IntegrityError, transaction
from django.test import TestCase

from .models import Category, Product, StockBalance


class StockBalanceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        category = Category.objects.create(name="Горячие блюда")
        cls.product = Product.objects.create(category=category, name="Омлет", price="76.00")

    def test_stock_balance_starts_at_zero_and_is_unique_per_product(self):
        balance = StockBalance.objects.create(product=self.product)
        self.assertEqual(balance.quantity, 0)
        with self.assertRaises(IntegrityError), transaction.atomic():
            StockBalance.objects.create(product=self.product, quantity=2)
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_balance.pk, balance.pk)

    def test_database_rejects_negative_stock(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            StockBalance.objects.create(product=self.product, quantity=-1)
        self.assertFalse(StockBalance.objects.exists())
