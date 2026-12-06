from django.contrib import admin

from .models import CanteenSettings, Category, Feedback, Product, StockBalance, StockMovement


admin.site.site_header = "Администрирование столовой"
admin.site.site_title = "Столовая ООО «А»"
admin.site.index_title = "Управление сервисом"
admin.site.enable_nav_sidebar = True


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name",)
    search_fields = ("name",)


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "price", "is_active", "stock_quantity")
    list_filter = ("category", "is_active")
    list_select_related = ("category", "stock_balance")
    search_fields = ("name", "category__name")

    @admin.display(description="Остаток порций", ordering="stock_balance__quantity")
    def stock_quantity(self, product):
        balance = getattr(product, "stock_balance", None)
        return balance.quantity if balance else 0


class ReadOnlyStockAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(StockBalance)
class StockBalanceAdmin(ReadOnlyStockAdmin):
    list_display = ("product", "quantity")
    list_select_related = ("product", "product__category")
    list_filter = ("product__category",)
    search_fields = ("product__name",)


@admin.register(StockMovement)
class StockMovementAdmin(ReadOnlyStockAdmin):
    list_display = ("created_at", "kind", "product", "quantity", "received_by")
    list_select_related = ("product", "received_by")
    list_filter = ("kind", "product__category", "created_at")
    search_fields = ("product__name", "received_by__username")
    date_hierarchy = "created_at"


@admin.register(Feedback)
class FeedbackAdmin(admin.ModelAdmin):
    list_display = ("created_at", "name", "status")
    readonly_fields = ("created_at", "name", "email", "message")
    list_filter = ("status", "created_at")
    search_fields = ("name", "message")

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(CanteenSettings)
class CanteenSettingsAdmin(admin.ModelAdmin):
    fields = ("name", "author_name", "working_hours", "contact_email")

    def has_add_permission(self, request):
        return super().has_add_permission(request) and not CanteenSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False
