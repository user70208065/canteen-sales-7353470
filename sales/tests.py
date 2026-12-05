from decimal import Decimal

from django.db import IntegrityError, transaction
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from sales.models import Category, Product, Sale, SaleLine


class HomePageTests(SimpleTestCase):
    def test_home_page_shows_demo_menu(self):
        response = self.client.get(reverse("home"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "sales/home.html")
        self.assertContains(response, "Учёт продаж столовой")
        self.assertContains(response, "Гречка с куриной котлетой")
        self.assertContains(response, "175&nbsp;₽")


class SalesSchemaTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        category = Category.objects.create(name="Супы")
        cls.product = Product.objects.create(
            category=category, name="Борщ со сметаной", price=Decimal("95.00")
        )
        cls.sale = Sale.objects.create()

    def test_catalog_price_change_preserves_sale_price(self):
        line = SaleLine.objects.create(
            sale=self.sale,
            product=self.product,
            quantity=2,
            unit_price=self.product.price,
        )
        Product.objects.filter(pk=self.product.pk).update(price=Decimal("120.00"))

        line.refresh_from_db()

        self.assertEqual(line.unit_price, Decimal("95.00"))
        self.assertEqual(line.product.price, Decimal("120.00"))

    def test_database_rejects_zero_quantity(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            SaleLine.objects.create(
                sale=self.sale, product=self.product, quantity=0, unit_price=Decimal("95.00")
            )

        self.assertEqual(self.sale.lines.count(), 0)
