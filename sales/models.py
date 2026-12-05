from decimal import Decimal

from django.db import models
from django.utils import timezone


class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "категория"
        verbose_name_plural = "категории"

    def __str__(self):
        return self.name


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


class Sale(models.Model):
    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    request_id = models.UUIDField(null=True, unique=True, editable=False)

    @property
    def total(self):
        return sum((line.line_total for line in self.lines.all()), Decimal("0.00"))

    class Meta:
        ordering = ["-created_at", "-pk"]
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
