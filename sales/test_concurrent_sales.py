from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import connections
from django.test import TransactionTestCase, skipUnlessDBFeature

from .models import Category, Product, Sale, SaleLine, StockBalance, StockMovement
from .services import register_sale


@skipUnlessDBFeature("has_select_for_update")
class ConcurrentSaleTests(TransactionTestCase):
    def setUp(self):
        category = Category.objects.create(name="Учебная категория")
        self.product = Product.objects.create(category=category, name="Последняя порция", price="42.50")
        StockBalance.objects.create(product=self.product, quantity=1)
        self.cashier = get_user_model().objects.create_user(username="concurrent-cashier")

    def submit_together(self, first_request, second_request):
        barrier = Barrier(2, timeout=8)
        product_id, cashier_id = self.product.pk, self.cashier.pk

        def buy(request_id):
            try:
                cashier = get_user_model().objects.get(pk=cashier_id)
                barrier.wait()
                sale = register_sale(
                    request_id=request_id, product_id=product_id, quantity=1, cashier=cashier,
                )
                return sale.pk, None
            except ValidationError as error:
                return None, error.messages[0]
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as executor:
            first = executor.submit(buy, first_request)
            second = executor.submit(buy, second_request)
            return first.result(timeout=12), second.result(timeout=12)

    def assert_one_sale_and_empty_stock(self):
        self.assertEqual(Sale.objects.count(), 1)
        self.assertEqual(SaleLine.objects.count(), 1)
        self.assertEqual(StockMovement.objects.filter(kind=StockMovement.Kind.SALE).count(), 1)
        self.assertEqual(StockBalance.objects.get(product=self.product).quantity, 0)

    def test_only_one_distinct_order_can_sell_the_last_portion(self):
        results = self.submit_together(uuid4(), uuid4())
        errors = [error for _, error in results if error is not None]
        self.assertEqual(errors, ["На остатке недостаточно порций."])
        self.assertEqual(sum(pk is not None for pk, _ in results), 1)
        self.assert_one_sale_and_empty_stock()

    def test_duplicate_concurrent_requests_return_the_same_sale(self):
        request_id = uuid4()
        first, second = self.submit_together(request_id, request_id)
        self.assertIsNotNone(first[0])
        self.assertIsNone(first[1])
        self.assertEqual(first, second)
        self.assert_one_sale_and_empty_stock()
