from io import StringIO

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.test import TestCase

from .roles import ADMIN, CASHIER, MANAGER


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
