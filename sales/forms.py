from django import forms

from .models import MAX_QUANTITY, Product


class StaffProfileForm(forms.Form):
    display_name = forms.CharField(label="Имя для интерфейса", max_length=100)


class ProductQuantityForm(forms.Form):
    request_id = forms.UUIDField(widget=forms.HiddenInput)
    product = forms.ModelChoiceField(
        queryset=Product.objects.filter(is_active=True),
        label="Позиция меню",
        empty_label="Выберите блюдо или напиток",
    )


class SaleProductSelect(forms.Select):
    def create_option(self, name, value, label, selected, index, subindex=None, attrs=None):
        option = super().create_option(name, value, label, selected, index, subindex, attrs)
        if hasattr(value, "instance"):
            product = value.instance
            balance = getattr(product, "stock_balance", None)
            option["attrs"].update({"data-price": str(product.price),
                                    "data-stock": balance.quantity if balance else 0})
        return option


class SaleRegistrationForm(ProductQuantityForm):
    quoted_cents = forms.IntegerField(required=False, min_value=0, widget=forms.HiddenInput)
    product = forms.ModelChoiceField(
        queryset=Product.objects.filter(is_active=True).select_related("stock_balance"),
        label="Позиция меню", empty_label="Выберите блюдо или напиток", widget=SaleProductSelect,
    )
    quantity = forms.IntegerField(
        label="Количество порций", initial=1, min_value=1, max_value=MAX_QUANTITY
    )


class StockReceiptForm(ProductQuantityForm):
    quantity = forms.IntegerField(label="Поступило порций", min_value=1, max_value=MAX_QUANTITY)
