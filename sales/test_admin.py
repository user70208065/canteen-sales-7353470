from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Category
from .roles import ADMIN, MANAGER, configure_role_groups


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
