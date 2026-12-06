from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from .roles import ADMIN, CASHIER, MANAGER, configure_role_groups


ALL_STAFF = {ADMIN, CASHIER, MANAGER}
INVENTORY_STAFF = {ADMIN, MANAGER}
CABINET_ACCESS = {
    "account_home": ALL_STAFF,
    "account_profile": ALL_STAFF,
    "sale_history": ALL_STAFF,
    "sale_report": ALL_STAFF,
    "sale_report_docx": ALL_STAFF,
    "sale_report_xlsx": ALL_STAFF,
    "account_stock": INVENTORY_STAFF,
    "stock_receipt": INVENTORY_STAFF,
    "document_list": INVENTORY_STAFF,
    "document_upload": INVENTORY_STAFF,
    "sale_register": {CASHIER},
}
ADMIN_PAGES = (
    "admin:sales_category_changelist",
    "admin:sales_product_changelist",
    "admin:sales_stockbalance_changelist",
    "admin:sales_stockmovement_changelist",
    "admin:sales_feedback_changelist",
    "admin:sales_canteensettings_changelist",
)


class AccessMatrixTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        groups = configure_role_groups()
        users = get_user_model().objects
        cls.staff = {}
        for index, role in enumerate((ADMIN, CASHIER, MANAGER)):
            account = users.create_user(username=f"matrix-{index}", is_staff=role == ADMIN)
            account.groups.add(groups[role])
            cls.staff[role] = account
        cls.unassigned = users.create_user(username="matrix-unassigned")

    def test_public_and_protected_routes_match_the_role_matrix(self):
        guest = Client()
        self.assertEqual(guest.get(reverse("home")).status_code, 200)
        self.assertEqual(guest.get(reverse("feedback")).status_code, 200)
        for route in CABINET_ACCESS:
            with self.subTest(role="guest", route=route):
                path = reverse(route)
                self.assertRedirects(
                    guest.get(path), f"{reverse('login')}?next={path}", fetch_redirect_response=False,
                )

        for role, account in {**self.staff, "без роли": self.unassigned}.items():
            self.client.force_login(account)
            for route, allowed in CABINET_ACCESS.items():
                with self.subTest(role=role, route=route):
                    response = self.client.get(reverse(route))
                    self.assertEqual(response.status_code, 200 if role in allowed else 403)
            for route in ADMIN_PAGES:
                with self.subTest(role=role, route=route):
                    self.assertEqual(self.client.get(reverse(route)).status_code, 200 if role == ADMIN else 302)
