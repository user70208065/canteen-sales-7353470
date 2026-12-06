from decimal import Decimal
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Category, Product, StockBalance
from .roles import ADMIN, MANAGER, configure_role_groups
from .services import receive_stock


class CatalogAdminTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        groups = configure_role_groups()
        users = get_user_model().objects
        cls.administrator = users.create_user(username="catalog-admin", is_staff=True)
        cls.administrator.groups.add(groups[ADMIN])
        cls.manager = users.create_user(username="catalog-manager")
        cls.manager.groups.add(groups[MANAGER])

    def test_administrator_adds_and_renames_category(self):
        self.client.force_login(self.administrator)
        add_url = reverse("admin:sales_category_add")
        index_url = reverse("admin:sales_category_changelist")

        self.assertContains(self.client.get(add_url), "Администрирование столовой")
        response = self.client.post(add_url, {"name": "Горячие блюда", "_save": "1"})
        self.assertRedirects(response, index_url)
        category = Category.objects.get()
        response = self.client.post(
            reverse("admin:sales_category_change", args=[category.pk]),
            {"name": "Основные блюда", "_save": "1"},
        )
        self.assertRedirects(response, index_url)
        category.refresh_from_db()
        self.assertEqual(category.name, "Основные блюда")

    def test_manager_cannot_add_categories_in_admin(self):
        self.client.force_login(self.manager)
        url = reverse("admin:sales_category_add")
        response = self.client.post(url, {"name": "Скрытая категория", "_save": "1"})
        self.assertRedirects(response, f"{reverse('admin:login')}?next={url}")
        self.assertFalse(Category.objects.exists())

    def test_administrator_creates_changes_and_filters_products(self):
        self.client.force_login(self.administrator)
        category = Category.objects.create(name="Выпечка")
        url = reverse("admin:sales_product_add")
        index_url = reverse("admin:sales_product_changelist")
        data = {"category": category.pk, "name": "Булочка", "price": "45.50", "_save": "1"}
        response = self.client.post(url, {**data, "is_active": "on"})
        self.assertRedirects(response, index_url)
        product = Product.objects.get()
        self.assertEqual(product.price, Decimal("45.50"))
        self.assertTrue(product.is_active)

        change_url = reverse("admin:sales_product_change", args=[product.pk])
        response = self.client.post(change_url, {**data, "price": "49.00"})
        self.assertRedirects(response, index_url)
        product.refresh_from_db()
        self.assertEqual(product.price, Decimal("49.00"))
        self.assertFalse(product.is_active)
        self.assertNotContains(self.client.get(index_url, {"is_active__exact": "1"}), "Булочка")
        self.assertContains(self.client.get(index_url, {"is_active__exact": "0"}), "Булочка")

    def test_administrator_cannot_save_a_negative_price(self):
        self.client.force_login(self.administrator)
        category = Category.objects.create(name="Выпечка")
        response = self.client.post(
            reverse("admin:sales_product_add"),
            {"category": category.pk, "name": "Булочка", "price": "-1.00", "_save": "1"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["adminform"].form.errors)
        self.assertFalse(Product.objects.exists())

    def test_product_list_shows_stock_for_existing_and_new_products(self):
        self.client.force_login(self.administrator)
        category = Category.objects.create(name="Выпечка")
        product = Product.objects.create(category=category, name="Пирожок", price="35.00")
        Product.objects.create(category=category, name="Булочка", price="45.00")
        StockBalance.objects.create(product=product, quantity=18)

        response = self.client.get(reverse("admin:sales_product_changelist"))

        self.assertContains(response, "Остаток порций")
        self.assertContains(response, '<td class="field-stock_quantity">18</td>', html=True)
        self.assertContains(response, '<td class="field-stock_quantity">0</td>', html=True)

    def test_stock_admin_is_searchable_and_read_only(self):
        category = Category.objects.create(name="Супы")
        product = Product.objects.create(category=category, name="Учебный борщ", price="95.00")
        movement = receive_stock(
            request_id=uuid4(), product_id=product.pk, quantity=7, employee=self.manager
        )
        url = reverse("admin:sales_stockmovement_changelist")
        self.client.force_login(self.administrator)
        self.assertContains(self.client.get(url, {"q": "борщ"}), "Учебный борщ")
        self.assertNotContains(self.client.get(url, {"kind__exact": "sale"}), "Учебный борщ")
        change = reverse("admin:sales_stockmovement_change", args=[movement.pk])
        self.assertEqual(self.client.post(change, {"quantity": 200}).status_code, 403)
        self.assertEqual(StockBalance.objects.get(product=product).quantity, 7)
        self.client.force_login(self.manager)
        response = self.client.get(url)
        self.assertRedirects(response, f"{reverse('admin:login')}?next={url}")
