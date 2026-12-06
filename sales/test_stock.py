from uuid import uuid4

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from .models import MAX_QUANTITY, Category, Product, StockBalance, StockMovement
from .roles import CASHIER, MANAGER, configure_role_groups
from .services import receive_stock, register_sale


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


class StockReceiptTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        category = Category.objects.create(name="Горячие блюда")
        cls.product = Product.objects.create(category=category, name="Омлет", price="76.00")
        groups = configure_role_groups()
        users = get_user_model().objects
        cls.manager = users.create_user(username="stock-manager")
        cls.manager.groups.add(groups[MANAGER])
        cls.cashier = users.create_user(username="stock-cashier")
        cls.cashier.groups.add(groups[CASHIER])

    def test_manager_records_a_receipt_and_only_counts_each_submission_once(self):
        self.client.force_login(self.manager)
        url = reverse("stock_receipt")
        request_id = uuid4()
        data = {"request_id": request_id, "product": self.product.pk, "quantity": 12}
        self.assertRedirects(self.client.post(url, data), url)
        self.assertRedirects(self.client.post(url, data), url)
        self.assertContains(self.client.get(url), "Омлет, 12 порций")
        movement = StockMovement.objects.get()
        self.assertEqual(movement.request_id, request_id)
        self.assertEqual(movement.received_by, self.manager)
        self.assertEqual(StockBalance.objects.get(product=self.product).quantity, 12)

        data.update(request_id=uuid4(), quantity=3)
        self.assertRedirects(self.client.post(url, data), url)
        self.assertEqual(StockBalance.objects.get(product=self.product).quantity, 15)
        self.assertEqual(StockMovement.objects.count(), 2)

    def test_cashier_cannot_receive_stock(self):
        self.client.force_login(self.cashier)
        response = self.client.post(
            reverse("stock_receipt"),
            {"request_id": uuid4(), "product": self.product.pk, "quantity": 1},
        )
        self.assertEqual(response.status_code, 403)
        self.assertFalse(StockMovement.objects.exists())

    def test_manager_sees_current_stock_while_cashier_is_denied(self):
        path = reverse("account_stock")
        Product.objects.create(category=self.product.category, name="Салат", price="39.00")
        receive_stock(
            request_id=uuid4(), product_id=self.product.pk, quantity=4, employee=self.manager,
        )
        register_sale(
            request_id=uuid4(), product_id=self.product.pk, quantity=1, cashier=self.cashier,
        )
        self.client.force_login(self.manager)
        response = self.client.get(path)
        self.assertContains(response, "Омлет")
        self.assertContains(response, "Салат")
        self.assertEqual(
            {item.name: item.available_quantity for item in response.context["products"]},
            {"Омлет": 3, "Салат": 0},
        )
        self.client.force_login(self.cashier)
        self.assertEqual(self.client.get(path).status_code, 403)

    def test_invalid_receipt_does_not_change_stock_or_movement_history(self):
        StockBalance.objects.create(product=self.product, quantity=MAX_QUANTITY)
        with self.assertRaisesMessage(ValidationError, "Допустимый остаток будет превышен"):
            receive_stock(
                request_id=uuid4(), product_id=self.product.pk, quantity=1, employee=self.manager
            )
        self.assertFalse(StockMovement.objects.exists())
        self.assertEqual(StockBalance.objects.get(product=self.product).quantity, MAX_QUANTITY)
