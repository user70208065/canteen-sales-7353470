from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import CanteenSettings
from .roles import ADMIN, configure_role_groups


class CanteenSettingsTests(TestCase):
    def test_administrator_sets_author_in_the_public_footer(self):
        path = reverse("home")
        self.assertContains(self.client.get(path), "Писанов Павел Сергеевич")
        administrator = get_user_model().objects.create_user(username="settings-admin", is_staff=True)
        administrator.groups.add(configure_role_groups()[ADMIN])
        self.client.force_login(administrator)
        response = self.client.post(
            reverse("admin:sales_canteensettings_add"),
            {"name": "Учебная столовая", "author_name": "Имя для проверки", "_save": "1"},
        )
        self.assertRedirects(response, reverse("admin:sales_canteensettings_changelist"))
        self.assertEqual(CanteenSettings.objects.count(), 1)
        self.client.logout()
        self.assertContains(self.client.get(path), "Автор веб-сервиса: Имя для проверки")
