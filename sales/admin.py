from django.contrib import admin

from .models import Category, Product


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
    list_display = ("name", "category", "price", "is_active")
    list_filter = ("category", "is_active")
    list_select_related = ("category",)
    search_fields = ("name", "category__name")
