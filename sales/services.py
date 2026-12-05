from django.db import transaction

from .models import Product, Sale, SaleLine


@transaction.atomic
def register_sale(*, request_id, product_id, quantity, cashier=None):
    sale, created = Sale.objects.get_or_create(
        request_id=request_id, defaults={"cashier": cashier}
    )
    if created:
        # Фиксируем цену внутри той же транзакции, что и запись продажи.
        product = Product.objects.select_for_update().get(pk=product_id, is_active=True)
        SaleLine.objects.create(
            sale=sale, product=product, quantity=quantity, unit_price=product.price
        )
    return sale
