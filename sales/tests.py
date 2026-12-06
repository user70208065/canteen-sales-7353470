from decimal import Decimal
from io import StringIO
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.management import call_command

from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from sales.models import Category, Product, Sale, SaleLine, StockBalance, StockMovement
from sales.services import register_sale


class HomePageTests(TestCase):
    def test_home_page_shows_demo_menu(self):
        call_command("seed_demo", stdout=StringIO())
        response = self.client.get(reverse("home"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "sales/home.html")
        self.assertContains(response, "Учёт продаж столовой")
        self.assertContains(response, "Гречка с куриной котлетой")
        self.assertContains(response, "175&nbsp;₽")

    def test_home_page_reflects_price_changes_and_hides_inactive_items(self):
        category = Category.objects.create(name="Напитки")
        active = Product.objects.create(category=category, name="Морс", price=Decimal("60.50"))
        Product.objects.create(category=category, name="Закрытая позиция", price=5, is_active=False)
        response = self.client.get(reverse("home"))
        self.assertContains(response, "Морс")
        self.assertContains(response, "60,50&nbsp;₽")
        self.assertNotContains(response, "Закрытая позиция")

        active.is_active = False
        active.save(update_fields=["is_active"])
        self.assertContains(self.client.get(reverse("home")), "В меню пока нет доступных позиций.")


class PublicCategoryTests(TestCase):
    def test_visitor_can_select_a_category_and_only_see_its_active_dishes(self):
        drinks = Category.objects.create(name="Напитки")
        snacks = Category.objects.create(name="Закуски")
        Product.objects.create(category=drinks, name="Морс", price=50)
        Product.objects.create(category=drinks, name="Скрытый напиток", price=40, is_active=False)
        Product.objects.create(category=snacks, name="Скрытая закуска", price=60, is_active=False)

        drinks_path = reverse("menu_category", args=[drinks.pk])
        categories = self.client.get(reverse("menu_categories"))
        self.assertContains(categories, drinks_path)
        self.assertContains(categories, "Позиций доступно: 1")
        response = self.client.get(drinks_path)
        self.assertContains(response, "Морс")
        self.assertNotContains(response, "Скрытый напиток")
        empty = self.client.get(reverse("menu_category", args=[snacks.pk]))
        self.assertContains(empty, "В меню пока нет доступных позиций.")
        self.assertEqual(self.client.get(reverse("menu_category", args=[0])).status_code, 404)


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


class SaleRegistrationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        category = Category.objects.create(name="Супы")
        cls.product = Product.objects.create(
            category=category, name="Борщ со сметаной", price=Decimal("95.00")
        )
        StockBalance.objects.create(product=cls.product, quantity=5)
        cls.cashier = get_user_model().objects.create_user(username="demo_cashier")
        cls.cashier.user_permissions.add(
            *Permission.objects.filter(
                content_type__app_label="sales",
                codename__in=("add_sale", "view_sale"),
            )
        )

    def setUp(self):
        self.client.force_login(self.cashier)
        self.registration_url = reverse("sale_register")
        self.data = {
            "request_id": str(uuid4()),
            "product": self.product.pk,
            "quantity": 2,
        }

    def test_post_records_sale_at_catalog_price_and_displays_total(self):
        self.data["unit_price"] = "1.00"
        response = self.client.post(self.registration_url, self.data)
        sale = Sale.objects.get(request_id=self.data["request_id"])
        line = sale.lines.get()

        self.assertEqual(line.unit_price, Decimal("95.00"))
        self.assertEqual(line.quantity, 2)
        self.assertEqual(sale.cashier, self.cashier)
        self.assertEqual(sale.total, Decimal("190.00"))
        self.assertRedirects(response, reverse("sale_detail", args=[sale.pk]))
        self.assertContains(self.client.get(response["Location"]), "190,00&nbsp;₽")

    def test_repeated_post_records_sale_once(self):
        first = self.client.post(self.registration_url, self.data)
        second = self.client.post(self.registration_url, self.data)

        self.assertEqual(first["Location"], second["Location"])
        self.assertEqual(Sale.objects.count(), 1)
        self.assertEqual(SaleLine.objects.count(), 1)
        self.assertEqual(StockBalance.objects.get(product=self.product).quantity, 3)
        movement = StockMovement.objects.get()
        self.assertEqual(movement.kind, StockMovement.Kind.SALE)
        self.assertEqual(movement.sale_line, SaleLine.objects.get())

    def test_insufficient_stock_leaves_no_sale_or_movement(self):
        response = self.client.post(self.registration_url, {**self.data, "quantity": 6})
        self.assertFormError(response.context["form"], "quantity", "На остатке недостаточно порций.")
        self.assertFalse(Sale.objects.exists())
        self.assertFalse(StockMovement.objects.exists())
        self.assertEqual(StockBalance.objects.get(product=self.product).quantity, 5)

    def test_zero_quantity_does_not_record_sale(self):
        self.data["quantity"] = 0
        response = self.client.post(self.registration_url, self.data)

        self.assertEqual(response.status_code, 200)
        self.assertIn("quantity", response.context["form"].errors)
        self.assertFalse(Sale.objects.exists())

    def test_unavailable_product_does_not_record_sale(self):
        Product.objects.filter(pk=self.product.pk).update(is_active=False)
        response = self.client.post(self.registration_url, self.data)

        self.assertEqual(response.status_code, 200)
        self.assertIn("product", response.context["form"].errors)
        self.assertFalse(Sale.objects.exists())

    def test_closing_catalog_item_in_service_rolls_back_sale(self):
        Product.objects.filter(pk=self.product.pk).update(is_active=False)
        with self.assertRaises(Product.DoesNotExist):
            register_sale(request_id=uuid4(), product_id=self.product.pk, quantity=1)

        self.assertFalse(Sale.objects.exists())

    def test_account_without_permissions_cannot_record_sale(self):
        visitor = get_user_model().objects.create_user(username="demo_visitor")
        self.client.force_login(visitor)
        response = self.client.post(self.registration_url, self.data)

        self.assertEqual(response.status_code, 403)
        self.assertFalse(Sale.objects.exists())

    def test_registration_requires_sign_in(self):
        self.client.logout()
        response = self.client.get(self.registration_url)

        self.assertRedirects(response, reverse("login") + "?next=/sales/new/")


class DemoMenuTests(TestCase):
    def test_seed_command_is_repeatable_and_preserves_updated_prices(self):
        call_command("seed_demo", stdout=StringIO())
        Product.objects.filter(name="Борщ со сметаной").update(price=Decimal("105.00"))
        call_command("seed_demo", stdout=StringIO())

        self.assertEqual(Product.objects.count(), 4)
        self.assertEqual(Category.objects.count(), 4)
        self.assertEqual(
            Product.objects.get(name="Борщ со сметаной").price, Decimal("105.00")
        )
