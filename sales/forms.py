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


class SaleRegistrationForm(ProductQuantityForm):
    quantity = forms.IntegerField(
        label="Количество порций", initial=1, min_value=1, max_value=MAX_QUANTITY
    )


class StockReceiptForm(ProductQuantityForm):
    quantity = forms.IntegerField(label="Поступило порций", min_value=1, max_value=MAX_QUANTITY)
