from io import StringIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import Feedback, Sale, StaffProfile
from .roles import ADMIN, CASHIER, MANAGER, configure_role_groups


class RoleSetupTests(TestCase):
    def test_command_creates_three_distinct_permission_sets_and_is_repeatable(self):
        for _ in range(2):
            call_command("setup_roles", stdout=StringIO())

        self.assertSetEqual(
            set(Group.objects.values_list("name", flat=True)),
            {ADMIN, MANAGER, CASHIER},
        )
        expected_permissions = {
            ADMIN: (True, False, True),
            MANAGER: (False, False, True),
            CASHIER: (False, True, True),
        }
        for role, permissions in expected_permissions.items():
            with self.subTest(role=role):
                account = get_user_model().objects.create_user(username=role)
                account.groups.add(Group.objects.get(name=role))
                self.assertEqual(
                    tuple(
                        account.has_perm(permission)
                        for permission in (
                            "sales.change_product", "sales.add_sale", "sales.view_sale"
                        )
                    ),
                    permissions,
                )


class DemoAccountTests(TestCase):
    @patch.dict(
        "os.environ",
        {
            "CANTEEN_DEMO_ADMIN_PASSWORD": "local-admin-test-password",
            "CANTEEN_DEMO_MANAGER_PASSWORD": "local-manager-test-password",
            "CANTEEN_DEMO_CASHIER_PASSWORD": "local-cashier-test-password",
        },
    )
    def test_seeded_users_authenticate_and_repeat_run_preserves_credentials(self):
        call_command("seed_demo_users", stdout=StringIO())
        users = get_user_model().objects
        for role, username, password, staff in (
            (ADMIN, "demo-admin", "local-admin-test-password", True),
            (MANAGER, "demo-manager", "local-manager-test-password", False),
            (CASHIER, "demo-cashier", "local-cashier-test-password", False),
        ):
            with self.subTest(role=role):
                account = users.get(username=username)
                self.assertTrue(self.client.login(username=username, password=password))
                self.assertEqual(account.is_staff, staff)
                self.assertFalse(account.is_superuser)
                self.assertQuerySetEqual(account.groups.values_list("name", flat=True), [role])

        with patch.dict("os.environ", {}, clear=True):
            call_command("seed_demo_users", stdout=StringIO())
        self.assertEqual(users.count(), 3)
        self.assertTrue(
            users.get(username="demo-cashier").check_password("local-cashier-test-password")
        )

    def test_seed_rejects_existing_account_without_expected_role(self):
        users = get_user_model().objects
        users.create_user(username="demo-admin")
        with self.assertRaisesMessage(CommandError, "уже используется другой записью"):
            call_command("seed_demo_users", stdout=StringIO())
        self.assertEqual(users.count(), 1)


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class AccountEntryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.groups = configure_role_groups()

    def test_roles_land_on_their_workspace_and_get_relevant_links(self):
        password = "workspace-test-password"
        for role, route in (
            (ADMIN, "account_home"),
            (MANAGER, "account_home"),
            (CASHIER, "sale_register"),
        ):
            with self.subTest(role=role):
                account = get_user_model().objects.create_user(username=role, password=password)
                account.groups.add(self.groups[role])
                response = self.client.post(
                    reverse("login"), {"username": account.username, "password": password}
                )
                self.assertRedirects(response, reverse("account_entry"), fetch_redirect_response=False)
                self.assertRedirects(self.client.get(reverse("account_entry")), reverse(route))
                response = self.client.get(reverse("account_home"))
                self.assertContains(response, "Личный кабинет")
                if role == CASHIER:
                    self.assertContains(response, "Регистрация продажи")
                else:
                    self.assertNotContains(response, "Регистрация продажи")
                self.client.logout()

    def test_users_without_roles_cannot_open_the_workspace(self):
        path = reverse("account_home")
        self.assertRedirects(self.client.get(path), f"{reverse('login')}?next={path}")
        account = get_user_model().objects.create_user(username="viewer")
        self.client.force_login(account)
        self.assertEqual(self.client.get(path).status_code, 403)

    def test_workspace_counts_only_visible_sales_and_limits_feedback_to_administration(self):
        users = get_user_model().objects
        cashier = users.create_user(username="dashboard-cashier")
        cashier.groups.add(self.groups[CASHIER])
        manager = users.create_user(username="dashboard-manager")
        manager.groups.add(self.groups[MANAGER])
        admin = users.create_user(username="dashboard-admin", is_staff=True)
        admin.groups.add(self.groups[ADMIN])
        Sale.objects.create(cashier=cashier)
        Sale.objects.create()
        Feedback.objects.create(name="Учебный посетитель", message="Проверка очереди")
        Feedback.objects.create(name="Другой", message="Уже закрыто", status=Feedback.Status.RESOLVED)
        path = reverse("account_home")

        self.client.force_login(cashier)
        page = self.client.get(path)
        self.assertContains(page, "Мои продажи сегодня")
        self.assertEqual(page.context["sales_today"], 1)
        self.assertNotContains(page, "Новые обращения")
        self.assertNotContains(page, "Учесть поступление")

        self.client.force_login(manager)
        page = self.client.get(path)
        self.assertContains(page, "Продажи столовой сегодня")
        self.assertContains(page, "Учесть поступление")
        self.assertNotContains(page, "Новые обращения")
        self.assertEqual(page.context["sales_today"], 2)

        self.client.force_login(admin)
        page = self.client.get(path)
        self.assertContains(page, "Новые обращения")
        self.assertEqual(page.context["pending_feedback"], 1)

    def test_cashier_only_sees_own_receipts_while_manager_can_view_legacy_sales(self):
        users = get_user_model().objects
        cashier = users.create_user(username="cashier")
        cashier.groups.add(self.groups[CASHIER])
        manager = users.create_user(username="manager")
        manager.groups.add(self.groups[MANAGER])
        own_sale = Sale.objects.create(cashier=cashier)
        other_sale = Sale.objects.create(cashier=manager)
        legacy_sale = Sale.objects.create()

        self.client.force_login(cashier)
        self.assertEqual(self.client.get(reverse("sale_detail", args=[own_sale.pk])).status_code, 200)
        for sale in (other_sale, legacy_sale):
            self.assertEqual(self.client.get(reverse("sale_detail", args=[sale.pk])).status_code, 404)

        self.client.force_login(manager)
        for sale in (own_sale, other_sale, legacy_sale):
            self.assertEqual(self.client.get(reverse("sale_detail", args=[sale.pk])).status_code, 200)

    def test_employee_saves_only_own_profile_and_sees_it_in_the_workspace(self):
        users = get_user_model().objects
        cashier = users.create_user(username="profile-cashier")
        cashier.groups.add(self.groups[CASHIER])
        other = users.create_user(username="other")
        StaffProfile.objects.create(user=other, display_name="Другой сотрудник")
        self.client.force_login(cashier)

        path = reverse("account_profile")
        response = self.client.post(path, {"display_name": "  Кассир смены  ", "user": other.pk})
        self.assertRedirects(response, reverse("account_home"))
        self.assertContains(self.client.get(reverse("account_home")), "Кассир смены")
        self.assertEqual(cashier.staff_profile.display_name, "Кассир смены")
        self.assertEqual(other.staff_profile.display_name, "Другой сотрудник")

        response = self.client.post(path, {"display_name": " "})
        self.assertFormError(response.context["form"], "display_name", "Обязательное поле.")
        self.assertEqual(StaffProfile.objects.get(user=cashier).display_name, "Кассир смены")
