from decimal import Decimal
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.core import signing
from django.test import TestCase
from django.urls import reverse

from .models import Category, Product, Sale, StockBalance, StockMovement
from .pos import TOKEN_SALT
from .roles import CASHIER, MANAGER, configure_role_groups


class ReceiptIntegrationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        groups = configure_role_groups()
        users = get_user_model().objects
        cls.cashier = users.create_user("cashier-pos")
        cls.cashier.groups.add(groups[CASHIER])
        cls.manager = users.create_user("manager-pos")
        cls.manager.groups.add(groups[MANAGER])
        category = Category.objects.create(name="Обеды")
        cls.soup = Product.objects.create(category=category, name="Суп", price="85.50")
        cls.tea = Product.objects.create(category=category, name="Чай", price="25.00")
        for product in (cls.soup, cls.tea):
            StockBalance.objects.create(product=product, quantity=4)

    def receipt(self):
        return {"receipt_id": str(uuid4()), "items": [
            {"product_id": self.soup.pk, "quantity": 2, "unit_price_cents": 8550},
            {"product_id": self.tea.pk, "quantity": 1, "unit_price_cents": 2500},
        ]}

    def send(self, payload, user):
        token = signing.dumps(user.pk, salt=TOKEN_SALT) if user else ""
        return self.client.post(reverse("pos_receive_receipt"), payload,
                                content_type="application/json", HTTP_AUTHORIZATION="Bearer " + token)

    def balances(self):
        return dict(StockBalance.objects.values_list("product_id", "quantity"))

    def test_retransmission_and_report(self):
        self.client.force_login(self.cashier)
        self.assertContains(self.client.get(reverse("pos_emulator")), "Текущий чек")
        payload = self.receipt()
        created = self.send(payload, self.cashier)
        self.assertEqual(created.status_code, 201)
        self.assertEqual(Decimal(created.json()["total"]), Decimal("196.00"))
        payload["items"].reverse()
        replay = self.send(payload, self.cashier)
        self.assertEqual(replay.status_code, 200)
        self.assertEqual(replay.json()["sale_id"], created.json()["sale_id"])
        self.assertFalse(replay.json()["created"])
        payload["items"][0]["quantity"] = 2
        self.assertEqual(self.send(payload, self.cashier).status_code, 409)
        self.assertEqual(self.balances(), {self.soup.pk: 2, self.tea.pk: 3})
        self.assertEqual(StockMovement.objects.count(), 2)
        self.assertEqual(Sale.objects.count(), 1)
        self.client.force_login(self.manager)
        summary = self.client.get(reverse("sale_report")).context["summary"]
        self.assertEqual((summary["sale_count"], summary["quantity"], summary["revenue"]),
                         (1, 3, Decimal("196.00")))
        self.assertContains(self.client.get(reverse("sale_history")), created.json()["sale_url"])

    def test_two_portion_ticket_appears_once_in_manager_report(self):
        Product.objects.filter(pk=self.soup.pk).update(price=Decimal("95.00"))
        Product.objects.filter(pk=self.tea.pk).update(price=Decimal("55.00"))
        payload = {"receipt_id": str(uuid4()), "items": [
            {"product_id": self.soup.pk, "quantity": 1, "unit_price_cents": 9500},
            {"product_id": self.tea.pk, "quantity": 1, "unit_price_cents": 5500},
        ]}
        first = self.send(payload, self.cashier)
        repeated = self.send(payload, self.cashier)
        self.assertEqual((first.status_code, repeated.status_code), (201, 200))
        self.assertEqual(first.json()["sale_id"], repeated.json()["sale_id"])
        self.assertEqual(self.balances(), {self.soup.pk: 3, self.tea.pk: 3})
        self.assertEqual(StockMovement.objects.count(), 2)
        self.client.force_login(self.manager)
        summary = self.client.get(reverse("sale_report")).context["summary"]
        self.assertEqual((summary["sale_count"], summary["quantity"], summary["revenue"]),
                         (1, 2, Decimal("150.00")))

    def test_insufficient_second_item_rolls_back_whole_receipt(self):
        payload = self.receipt()
        payload["items"][1]["quantity"] = 5
        self.assertEqual(self.send(payload, self.cashier).status_code, 400)
        self.assertEqual(self.balances(), {self.soup.pk: 4, self.tea.pk: 4})
        self.assertFalse(Sale.objects.exists())
        self.assertFalse(StockMovement.objects.exists())

    def test_price_change_requires_confirmation_for_the_whole_receipt(self):
        payload = self.receipt()
        Product.objects.filter(pk=self.soup.pk).update(price="95.50")
        response = self.send(payload, self.cashier)
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["unit_prices_cents"][str(self.soup.pk)], 9550)
        self.assertEqual(self.balances(), {self.soup.pk: 4, self.tea.pk: 4})
        self.assertFalse(Sale.objects.exists())
        self.assertFalse(StockMovement.objects.exists())
        payload["items"][0]["unit_price_cents"] = 9550
        accepted = self.send(payload, self.cashier)
        self.assertEqual(accepted.status_code, 201)
        self.assertEqual(accepted.json()["total"], "216.00")
        Product.objects.filter(pk=self.soup.pk).update(price="100.00")
        for line in payload["items"]:
            del line["unit_price_cents"]
        replay = self.send(payload, self.cashier)
        self.assertEqual(replay.json()["total"], "216.00")
        self.assertEqual(replay.status_code, 200)
        payload["receipt_id"] = str(uuid4())
        self.assertEqual(self.send(payload, self.cashier).status_code, 409)

    def test_access_and_request_validation(self):
        payload = self.receipt()
        self.client.force_login(self.cashier)
        self.assertEqual(self.send(payload, None).status_code, 401)
        self.assertEqual(self.send(payload, self.manager).status_code, 403)
        payload["items"][1]["product_id"] = self.soup.pk
        self.assertEqual(self.send(payload, self.cashier).status_code, 400)
        self.client.force_login(self.manager)
        self.assertEqual(self.client.get(reverse("pos_emulator")).status_code, 403)
