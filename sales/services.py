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
