from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import Category, Product, Sale, StockBalance, StockMovement
from .roles import CASHIER, MANAGER, configure_role_groups


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class SaleWorkflowTests(TestCase):
    password = "test-only-canteen-password"

    @classmethod
    def setUpTestData(cls):
        groups = configure_role_groups()
        users = get_user_model().objects
        cls.manager = users.create_user(username="workflow-manager", password=cls.password)
        cls.manager.groups.add(groups[MANAGER])
        cls.cashier = users.create_user(username="workflow-cashier", password=cls.password)
        cls.cashier.groups.add(groups[CASHIER])
        category = Category.objects.create(name="Горячее")
        cls.product = Product.objects.create(category=category, name="Запеканка", price="47.50")

    def sign_in(self, username):
        browser = Client(enforce_csrf_checks=True)
        login = reverse("login")
        self.assertEqual(browser.get(login).status_code, 200)
        response = browser.post(login, {
            "username": username,
            "password": self.password,
            "csrfmiddlewaretoken": browser.cookies["csrftoken"].value,
        })
        target = "sale_register" if username == self.cashier.username else "account_home"
        self.assertRedirects(response, reverse(target), fetch_redirect_response=False)
        return browser

    def movement_form(self, browser, path, quantity):
        page = browser.get(path)
        self.assertEqual(page.status_code, 200)
        data = {
            "csrfmiddlewaretoken": browser.cookies["csrftoken"].value,
            "request_id": page.context["form"].initial["request_id"],
            "product": self.product.pk,
            "quantity": quantity,
        }
        return browser.post(path, data), data

    def test_receipt_sale_and_report_reconcile_across_roles(self):
        manager = self.sign_in(self.manager.username)
        cashier = self.sign_in(self.cashier.username)
        stock_receipt = reverse("stock_receipt")
        register = reverse("sale_register")

        self.assertEqual(cashier.get(stock_receipt).status_code, 403)
        self.assertEqual(manager.get(register).status_code, 403)
        received, _ = self.movement_form(manager, stock_receipt, quantity=7)
        self.assertRedirects(received, stock_receipt, fetch_redirect_response=False)

        sold, data = self.movement_form(cashier, register, quantity=3)
        sale = Sale.objects.get(request_id=data["request_id"])
        receipt = reverse("sale_detail", args=[sale.pk])
        self.assertRedirects(sold, receipt, fetch_redirect_response=False)
        self.assertContains(cashier.get(receipt), "142,50")
        self.assertRedirects(cashier.post(register, data), receipt, fetch_redirect_response=False)
        self.assertEqual(Sale.objects.count(), 1)
        self.assertEqual(StockBalance.objects.get(product=self.product).quantity, 4)
        self.assertQuerySetEqual(
            StockMovement.objects.order_by("pk").values_list("kind", flat=True),
            [StockMovement.Kind.RECEIPT, StockMovement.Kind.SALE],
            ordered=True,
        )

        current_date = timezone.localdate().isoformat()
        report = manager.get(reverse("sale_report"), {"start": current_date, "end": current_date})
        summary = report.context["summary"]
        self.assertEqual(summary["sale_count"], 1)
        self.assertEqual(summary["quantity"], 3)
        self.assertEqual(summary["revenue"], Decimal("142.50"))
        self.assertEqual(summary["items"][0]["name"], self.product.name)
        self.assertContains(manager.get(reverse("sale_history")), receipt)
