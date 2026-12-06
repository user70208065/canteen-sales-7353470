from decimal import Decimal
from pathlib import PurePath
from uuid import uuid4

from django.conf import settings
from django.db import models
from django.utils import timezone


MAX_QUANTITY = 2_147_483_647


class CanteenSettings(models.Model):
    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    name = models.CharField("название столовой", max_length=120, default="Столовая ООО «А»")
    author_name = models.CharField("ФИО автора", max_length=150, blank=True)
    working_hours = models.CharField("режим работы", max_length=200, blank=True)
    contact_email = models.EmailField("почта столовой", blank=True)

    class Meta:
        verbose_name = "настройки столовой"
        verbose_name_plural = "настройки столовой"
        constraints = [
            models.CheckConstraint(condition=models.Q(id=1), name="sales_one_canteen_settings")
        ]

    def __str__(self):
        return self.name


def document_storage_path(instance, filename):
    return f"documents/{uuid4().hex}{PurePath(filename).suffix.lower()}"


class DocumentQuerySet(models.QuerySet):
    def visible_to(self, user):
        if not user.has_perm("sales.view_document"):
            return self.none()
        if user.has_perm("sales.view_all_documents"):
            return self
        return self.filter(owner=user)


class Document(models.Model):
    title = models.CharField("название", max_length=150)
    file = models.FileField("файл", upload_to=document_storage_path, blank=True)
    content = models.BinaryField("содержимое", null=True)
    original_name = models.CharField("имя файла", max_length=255)
    size_bytes = models.PositiveIntegerField("размер")
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, verbose_name="загрузил"
    )
    created_at = models.DateTimeField("загружено", auto_now_add=True, db_index=True)
    objects = DocumentQuerySet.as_manager()

    class Meta:
        ordering = ["-created_at", "-pk"]
        permissions = [("view_all_documents", "Может просматривать документы всех сотрудников")]
        verbose_name = "документ"
        verbose_name_plural = "документы"

    def __str__(self):
        return self.title


class StaffProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="staff_profile",
        verbose_name="сотрудник",
    )
    display_name = models.CharField("имя для интерфейса", max_length=100)

    class Meta:
        verbose_name = "профиль сотрудника"
        verbose_name_plural = "профили сотрудников"

    def __str__(self):
        return self.display_name


class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "категория"
        verbose_name_plural = "категории"

    def __str__(self):
        return self.name


class Feedback(models.Model):
    class Status(models.TextChoices):
        NEW = "new", "Новое"
        REVIEWING = "reviewing", "В работе"
        RESOLVED = "resolved", "Закрыто"

    name = models.CharField("имя", max_length=100)
    email = models.EmailField("электронная почта для ответа", blank=True)
    message = models.CharField("сообщение", max_length=2000)
    created_at = models.DateTimeField("получено", auto_now_add=True, db_index=True)
    status = models.CharField("статус", max_length=9, choices=Status, default=Status.NEW)

    class Meta:
        ordering = ["-created_at", "-pk"]
        verbose_name = "обращение"
        verbose_name_plural = "обращения"

    def __str__(self):
        return f"Обращение №{self.pk}"


class Product(models.Model):
    category = models.ForeignKey(
        Category, on_delete=models.PROTECT, related_name="products"
    )
    name = models.CharField(max_length=150)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["category__name", "name"]
        verbose_name = "позиция меню"
        verbose_name_plural = "позиции меню"
        constraints = [
            models.UniqueConstraint(
                fields=["category", "name"], name="sales_product_unique_category_name"
            ),
            models.CheckConstraint(
                condition=models.Q(price__gte=0), name="sales_product_nonnegative_price"
            ),
        ]

    def __str__(self):
        return self.name


class StockBalance(models.Model):
    product = models.OneToOneField(
        Product, on_delete=models.PROTECT, related_name="stock_balance", verbose_name="позиция"
    )
    quantity = models.PositiveIntegerField("порций в наличии", default=0)

    class Meta:
        verbose_name = "остаток"
        verbose_name_plural = "остатки"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(quantity__gte=0), name="sales_stock_nonnegative"
            ),
        ]

    def __str__(self):
        return f"{self.product} — {self.quantity}"


class StockMovement(models.Model):
    class Kind(models.TextChoices):
        RECEIPT = "receipt", "Поступление"
        SALE = "sale", "Списание"

    request_id = models.UUIDField(unique=True, editable=False)
    product = models.ForeignKey(
        Product, on_delete=models.PROTECT, related_name="stock_movements", verbose_name="позиция"
    )
    kind = models.CharField("операция", max_length=7, choices=Kind, default=Kind.RECEIPT)
    quantity = models.PositiveIntegerField("количество порций")
    received_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT, verbose_name="ответственный"
    )
    sale_line = models.OneToOneField(
        "SaleLine", null=True, blank=True, on_delete=models.PROTECT, verbose_name="строка продажи"
    )
    created_at = models.DateTimeField("время", default=timezone.now, db_index=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
        verbose_name = "движение остатка"
        verbose_name_plural = "движения остатков"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(quantity__gt=0), name="sales_movement_positive_quantity"
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(kind="receipt", sale_line__isnull=True, received_by__isnull=False)
                    | models.Q(kind="sale", sale_line__isnull=False)
                ),
                name="sales_movement_matches_kind",
            ),
        ]

    def __str__(self):
        return f"{self.get_kind_display()} · {self.product} · {self.quantity}"


class SaleQuerySet(models.QuerySet):
    def visible_to(self, user):
        if not user.has_perm("sales.view_sale"):
            return self.none()
        if user.has_perm("sales.view_all_sales"):
            return self
        return self.filter(cashier=user)


class Sale(models.Model):
    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    request_id = models.UUIDField(null=True, unique=True, editable=False)
    cashier = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="registered_sales",
        verbose_name="кассир",
    )
    objects = SaleQuerySet.as_manager()

    @property
    def total(self):
        return sum((line.line_total for line in self.lines.all()), Decimal("0.00"))

    class Meta:
        ordering = ["-created_at", "-pk"]
        permissions = [("view_all_sales", "Может просматривать продажи всех кассиров")]
        verbose_name = "продажа"
        verbose_name_plural = "продажи"

    def __str__(self):
        return f"Продажа №{self.pk}"


class SaleLine(models.Model):
    sale = models.ForeignKey(Sale, on_delete=models.CASCADE, related_name="lines")
    product = models.ForeignKey(
        Product, on_delete=models.PROTECT, related_name="sale_lines"
    )
    quantity = models.PositiveIntegerField()
    # Цена фиксируется при продаже и сохраняется при изменении меню.
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)

    @property
    def line_total(self):
        return self.unit_price * self.quantity

    class Meta:
        ordering = ["pk"]
        verbose_name = "строка продажи"
        verbose_name_plural = "строки продажи"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(quantity__gt=0), name="sales_line_positive_quantity"
            ),
            models.CheckConstraint(
                condition=models.Q(unit_price__gte=0),
                name="sales_line_nonnegative_price",
            ),
        ]
