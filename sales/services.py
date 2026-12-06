from uuid import uuid4

from django.core.exceptions import ValidationError
from django.db import transaction

from .models import MAX_QUANTITY, Product, Sale, SaleLine, StockBalance, StockMovement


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


@transaction.atomic
def register_sale(*, request_id, product_id, quantity, cashier=None):
    if not 1 <= quantity <= MAX_QUANTITY:
        raise ValidationError("Укажите допустимое количество порций.")
    product = Product.objects.select_for_update().get(pk=product_id, is_active=True)
    sale, created = Sale.objects.get_or_create(
        request_id=request_id, defaults={"cashier": cashier}
    )
    if not created:
        line = sale.lines.filter(product=product, quantity=quantity).first()
        if sale.cashier != cashier or line is None:
            raise ValidationError("Откройте новую форму для другой продажи.")
        return sale

    balance = StockBalance.objects.select_for_update().filter(product=product).first()
    if balance is None or balance.quantity < quantity:
        raise ValidationError("На остатке недостаточно порций.")
    line = SaleLine.objects.create(
        sale=sale, product=product, quantity=quantity, unit_price=product.price
    )
    balance.quantity -= quantity
    balance.save(update_fields=["quantity"])
    StockMovement.objects.create(
        request_id=uuid4(),
        product=product,
        kind=StockMovement.Kind.SALE,
        quantity=quantity,
        sale_line=line,
        received_by=cashier,
    )
    return sale
