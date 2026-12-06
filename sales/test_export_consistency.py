from datetime import datetime
from decimal import Decimal
from io import BytesIO

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from docx import Document as WordDocument
from openpyxl import load_workbook

from .models import Category, Product, Sale, SaleLine
from .roles import MANAGER, configure_role_groups


class ExportConsistencyTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.manager = get_user_model().objects.create_user(username="exports-manager")
        cls.manager.groups.add(configure_role_groups()[MANAGER])
        drinks = Category.objects.create(name="Напитки")
        soups = Category.objects.create(name="Супы")
        tea = Product.objects.create(category=drinks, name="Чай", price="65.10")
        soup = Product.objects.create(category=soups, name="Суп", price="94.60")
        sale = Sale.objects.create(created_at=timezone.make_aware(datetime(2026, 12, 6, 0, 15)))
        outside = Sale.objects.create(
            created_at=timezone.make_aware(datetime(2026, 12, 7, 0, 1))
        )
        for source, product, amount in ((sale, tea, 2), (sale, soup, 1), (outside, soup, 3)):
            SaleLine.objects.create(
                sale=source, product=product, quantity=amount, unit_price=product.price,
            )

    def test_period_items_categories_and_grand_total_match_in_both_downloads(self):
        self.client.force_login(self.manager)
        query = {"start": "2026-12-05", "end": "2026-12-06"}
        html = self.client.get(reverse("sale_report"), query).context["summary"]
        self.assertEqual(html["sale_count"], 1)
        self.assertEqual(html["quantity"], 3)
        self.assertEqual(html["revenue"], Decimal("224.80"))
        expected_items = [
            (row["category"], row["name"], row["quantity"], row["revenue"]) for row in html["items"]
        ]
        expected_categories = [
            (row["name"], row["quantity"], row["revenue"]) for row in html["categories"]
        ]

        excel = self.client.get(reverse("sale_report_xlsx"), query)
        workbook = load_workbook(BytesIO(excel.content), read_only=True)
        try:
            overview = workbook["Сводка"]
            self.assertEqual(overview["B2"].value.date().isoformat(), query["start"])
            self.assertEqual(overview["B3"].value.date().isoformat(), query["end"])
            self.assertEqual(Decimal(str(overview["B6"].value)), html["revenue"])
            for name, expected in (("По блюдам", expected_items), ("По категориям", expected_categories)):
                rows = workbook[name].iter_rows(min_row=2, values_only=True)
                self.assertEqual([(*row[:-1], Decimal(str(row[-1]))) for row in rows], expected)
        finally:
            workbook.close()

        exported = self.client.get(reverse("sale_report_docx"), query)
        document = WordDocument(BytesIO(exported.content))
        self.assertIn("05.12.2026", document.paragraphs[1].text)
        self.assertIn("06.12.2026", document.paragraphs[1].text)
        self.assertIn("224,80", document.paragraphs[3].text)
        for table, expected in zip(document.tables, (expected_items, expected_categories), strict=True):
            values = [tuple(cell.text for cell in row.cells) for row in table.rows[1:]]
            self.assertEqual(
                [(*row[:-2], int(row[-2]), Decimal(row[-1].replace(",", "."))) for row in values],
                expected,
            )
