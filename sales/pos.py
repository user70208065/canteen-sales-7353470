import json
from uuid import UUID, uuid5

from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required, permission_required
from django.core import signing
from django.core.exceptions import RequestDataTooBig, ValidationError
from django.http import JsonResponse
from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST, require_safe

from .models import MAX_QUANTITY, Product
from .services import PriceChanged, SaleRequestConflict, register_receipt


POS_PERMISSIONS = ("sales.add_sale", "sales.view_sale")
TOKEN_SALT = "sales.pos.receipt.v1"
TOKEN_LIFETIME = 15 * 60
MAX_RECEIPT_ITEMS = 30
RECEIPT_NAMESPACE = UUID("483c9c66-1b9a-45f6-82f3-20681eda240e")


@never_cache
@require_safe
@login_required
@permission_required(POS_PERMISSIONS, raise_exception=True)
def emulator(request):
    products = Product.objects.filter(is_active=True).select_related("category", "stock_balance")
    return render(request, "sales/pos_emulator.html", {
        "products": products,
        "token": signing.dumps(request.user.pk, salt=TOKEN_SALT),
        "max_quantity": MAX_QUANTITY,
        "max_items": MAX_RECEIPT_ITEMS,
    })


def parse_receipt(raw):
    try:
        payload = json.loads(raw)
        receipt_id = UUID(payload["receipt_id"])
        lines = payload["items"]
    except (ValueError, TypeError, KeyError, AttributeError) as error:
        raise ValidationError("Передайте идентификатор UUID и позиции чека в JSON.") from error
    if not isinstance(lines, list) or not 1 <= len(lines) <= MAX_RECEIPT_ITEMS:
        raise ValidationError(f"В чеке должно быть от 1 до {MAX_RECEIPT_ITEMS} разных позиций.")

    items = {}
    prices = {}
    for line in lines:
        if not isinstance(line, dict):
            raise ValidationError("Каждой строке нужны номер позиции и количество порций.")
        product_id, quantity = line.get("product_id"), line.get("quantity")
        if type(product_id) is not int or not 1 <= product_id <= 2**63 - 1:
            raise ValidationError("Номер позиции должен быть положительным целым числом.")
        if type(quantity) is not int or not 1 <= quantity <= MAX_QUANTITY:
            raise ValidationError("Укажите допустимое количество порций целым числом.")
        if product_id in items:
            raise ValidationError("Укажите каждую позицию чека один раз.")
        items[product_id] = quantity
        if "unit_price_cents" in line:
            price = line["unit_price_cents"]
            if type(price) is not int or not 0 <= price <= 9999999999:
                raise ValidationError("Цена позиции должна быть указана в копейках.")
            prices[product_id] = price
    return receipt_id, items, prices


def error_response(message, status, *, headers=None):
    return JsonResponse({"error": message}, status=status, headers=headers)


# This endpoint accepts an explicit Authorization header only, never a session cookie.
@csrf_exempt
@never_cache
@require_POST
def receive_receipt(request):
    scheme, _, token = request.headers.get("Authorization", "").partition(" ")
    try:
        user_id = signing.loads(token if scheme.lower() == "bearer" else "", salt=TOKEN_SALT, max_age=TOKEN_LIFETIME)
    except signing.BadSignature:
        return error_response("Ключ кассы отсутствует или истёк. Откройте эмулятор снова.", 401,
                              headers={"WWW-Authenticate": "Bearer"})
    cashier = get_user_model().objects.filter(pk=user_id, is_active=True).first()
    if cashier is None or not cashier.has_perms(POS_PERMISSIONS):
        return error_response("Учётная запись не может регистрировать продажи.", 403)

    if request.content_type != "application/json":
        return error_response("Передайте чек в формате application/json.", 415)
    try:
        raw = request.body
    except RequestDataTooBig:
        return error_response("Чек превышает допустимый размер.", 413)
    if len(raw) > 8192:
        return error_response("Чек превышает допустимый размер.", 413)

    try:
        receipt_id, items, prices = parse_receipt(raw)
        sale, created = register_receipt(
            request_id=uuid5(RECEIPT_NAMESPACE, str(receipt_id)), items=items, cashier=cashier,
            quoted_prices=prices,
        )
    except PriceChanged as error:
        return JsonResponse({"error": error.messages[0], "code": "price_changed",
                             "unit_prices_cents": error.prices}, status=409)
    except SaleRequestConflict:
        return error_response("Этот номер чека уже использован для другой продажи.", 409)
    except Product.DoesNotExist:
        return error_response("Одна из позиций меню отсутствует или отключена.", 400)
    except ValidationError as error:
        return error_response(error.messages[0], 400)

    return JsonResponse({
        "receipt_id": str(receipt_id),
        "sale_id": sale.pk,
        "sale_url": reverse("sale_detail", args=[sale.pk]),
        "total": str(sale.total),
        "created": created,
    }, status=201 if created else 200)
