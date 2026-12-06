from datetime import datetime
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Category, Product, Sale, SaleLine
from .roles import CASHIER, MANAGER, configure_role_groups


class ReportingTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        accounts = get_user_model().objects
        groups = configure_role_groups()
        cls.cashier = accounts.create_user(username="history-cashier")
        cls.cashier.groups.add(groups[CASHIER])
        cls.manager = accounts.create_user(username="history-manager")
        cls.manager.groups.add(groups[MANAGER])
        cls.own = Sale.objects.create(
            cashier=cls.cashier, created_at=timezone.make_aware(datetime(2026, 12, 6, 9))
        )
        cls.other = Sale.objects.create(created_at=cls.own.created_at)
        cls.earlier = Sale.objects.create(
            cashier=cls.cashier, created_at=timezone.make_aware(datetime(2026, 12, 5, 9))
        )

    def test_sales_history_uses_role_visibility_and_date_range(self):
        query = {"start": "2026-12-06", "end": "2026-12-06"}
        url = reverse("sale_history")
        self.assertEqual(self.client.get(url).status_code, 302)
        self.client.force_login(self.cashier)
        page = self.client.get(url, query)
        self.assertContains(page, reverse("sale_detail", args=[self.own.pk]))
        self.assertNotContains(page, reverse("sale_detail", args=[self.other.pk]))
        self.assertNotContains(page, reverse("sale_detail", args=[self.earlier.pk]))
        self.client.force_login(self.manager)
        self.assertContains(self.client.get(url, query), reverse("sale_detail", args=[self.other.pk]))

    def test_history_reports_invalid_range_and_empty_results(self):
        self.client.force_login(self.manager)
        url = reverse("sale_history")
        page = self.client.get(url, {"start": "2026-12-07", "end": "2026-12-06"})
        self.assertContains(page, "Конечная дата должна быть не раньше начальной.")
        page = self.client.get(url, {"start": "2026-12-07"})
        self.assertContains(page, "Продаж за выбранный период нет.")

    def test_report_totals_use_recorded_prices_and_inclusive_local_dates(self):
        category = Category.objects.create(name="Напитки")
        product = Product.objects.create(category=category, name="Морс", price="99.00")
        self.own.created_at = timezone.make_aware(datetime(2026, 12, 6, 0, 1))
        self.own.save(update_fields=["created_at"])
        SaleLine.objects.create(sale=self.own, product=product, quantity=2, unit_price="0.10")
        SaleLine.objects.create(sale=self.other, product=product, quantity=1, unit_price="0.20")
        SaleLine.objects.create(sale=self.earlier, product=product, quantity=10, unit_price="25.00")
        path = reverse("sale_report")
        period = {"start": "2026-12-06", "end": "2026-12-06"}

        self.client.force_login(self.manager)
        page = self.client.get(path, period)
        self.assertEqual(page.context["summary"], {
            "sale_count": 2, "quantity": 3, "revenue": Decimal("0.40")
        })
        self.client.force_login(self.cashier)
        page = self.client.get(path, period)
        self.assertEqual(page.context["summary"], {
            "sale_count": 1, "quantity": 2, "revenue": Decimal("0.20")
        })
        error = self.client.get(path, {"start": "2026-12-07", "end": "2026-12-06"})
        self.assertIsNone(error.context["summary"])
        self.assertContains(error, "Конечная дата должна быть не раньше начальной.")
