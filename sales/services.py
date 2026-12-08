from uuid import uuid4

from django.core.exceptions import ValidationError
from django.db import transaction

from .models import MAX_QUANTITY, Product, Sale, SaleLine, StockBalance, StockMovement


class SaleRequestConflict(ValidationError):
    pass


class PriceChanged(ValidationError):
    def __init__(self, prices):
        self.prices = prices
        super().__init__("Цена изменилась. Сверьте сумму и подтвердите продажу ещё раз.")


@transaction.atomic
def receive_stock(*, request_id, product_id, quantity, employee):
    if not 1 <= quantity <= MAX_QUANTITY:
        raise ValidationError("Укажите допустимое количество порций.")

    product = Product.objects.select_for_update().get(pk=product_id, is_active=True)
    movement, created = StockMovement.objects.get_or_create(
        request_id=request_id,
        defaults={"product": product, "quantity": quantity, "received_by": employee},
    )
    if not created:
        if (movement.product_id, movement.quantity, movement.received_by_id) != (
            product_id, quantity, employee.pk
        ):
            raise ValidationError("Откройте новую форму для другого поступления.")
        return movement

    balance, _ = StockBalance.objects.select_for_update().get_or_create(product=product)
    if balance.quantity > MAX_QUANTITY - quantity:
        raise ValidationError("Допустимый остаток будет превышен.")
    balance.quantity += quantity
    balance.save(update_fields=["quantity"])
    return movement


def register_sale(*, request_id, product_id, quantity, cashier=None, quoted_cents=None):
    sale, _ = register_receipt(
        request_id=request_id, items={product_id: quantity}, cashier=cashier,
        quoted_prices={product_id: quoted_cents} if quoted_cents is not None else None,
    )
    return sale


@transaction.atomic
def register_receipt(*, request_id, items, cashier, quoted_prices=None):
    if not items or any(not 1 <= quantity <= MAX_QUANTITY for quantity in items.values()):
        raise ValidationError("Укажите допустимое количество порций.")
    sale, created = Sale.objects.get_or_create(
        request_id=request_id, defaults={"cashier": cashier}
    )
    if not created:
        registered = dict(sale.lines.values_list("product_id", "quantity"))
        if sale.cashier != cashier or registered != items:
            raise SaleRequestConflict("Откройте новую форму для другой продажи.")
        return sale, False

    # Use the same lock order for manual sales and receipts with several items.
    products = list(Product.objects.select_for_update().filter(pk__in=items, is_active=True).order_by("pk"))
    if len(products) != len(items):
        raise Product.DoesNotExist
    current_prices = {product.pk: int(product.price * 100) for product in products}
    if quoted_prices is not None and quoted_prices != current_prices:
        raise PriceChanged(current_prices)
    balances = {
        balance.product_id: balance
        for balance in StockBalance.objects.select_for_update().filter(product_id__in=items).order_by("product_id")
    }
    if any(product_id not in balances or balances[product_id].quantity < quantity
           for product_id, quantity in items.items()):
        raise ValidationError("На остатке недостаточно порций.")

    for product in products:
        quantity = items[product.pk]
        line = SaleLine.objects.create(sale=sale, product=product, quantity=quantity, unit_price=product.price)
        balance = balances[product.pk]
        balance.quantity -= quantity
        balance.save(update_fields=["quantity"])
        StockMovement.objects.create(
            request_id=uuid4(), product=product, kind=StockMovement.Kind.SALE,
            quantity=quantity, sale_line=line, received_by=cashier,
        )
    return sale, True
