from uuid import uuid4

from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.contrib.auth.views import LoginView
from django.core.exceptions import ValidationError
from django.db.models import Count, IntegerField, Q
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_safe

from .forms import SaleRegistrationForm, StaffProfileForm, StockReceiptForm
from .models import Category, Feedback, Product, Sale, StaffProfile, StockMovement
from .services import receive_stock, register_sale


@require_safe
def home(request):
    items = Product.objects.filter(is_active=True).select_related("category")
    return render(request, "sales/home.html", {"menu_items": items})


@require_safe
def menu_available(request):
    items = Product.objects.filter(
        is_active=True, stock_balance__quantity__gt=0
    ).select_related("category")
    return render(request, "sales/menu_available.html", {"menu_items": items})


@require_safe
def menu_categories(request):
    categories = Category.objects.annotate(
        active_items=Count("products", filter=Q(products__is_active=True))
    )
    return render(request, "sales/menu_categories.html", {"categories": categories})


@require_safe
def menu_category(request, pk):
    category = get_object_or_404(Category, pk=pk)
    items = category.products.filter(is_active=True).select_related("category")
    return render(
        request, "sales/menu_category.html", {"selected_category": category, "menu_items": items}
    )


@require_safe
def menu_product(request, pk):
    products = Product.objects.select_related("category", "stock_balance")
    product = get_object_or_404(products, pk=pk, is_active=True)
    balance = getattr(product, "stock_balance", None)
    return render(
        request,
        "sales/menu_product.html",
        {"product": product, "available": balance is not None and balance.quantity > 0},
    )


def start_route(user):
    if user.has_perms(("sales.add_sale", "sales.view_sale")):
        return "sale_register"
    if user.has_perm("sales.view_sale"):
        return "account_home"
    return "home"


class StaffLoginView(LoginView):
    template_name = "sales/login.html"

    def get_default_redirect_url(self):
        return reverse(start_route(self.request.user))


@require_safe
@login_required
def account_entry(request):
    return redirect(start_route(request.user))


@require_safe
@login_required
@permission_required("sales.view_sale", raise_exception=True)
def account_home(request):
    profile = StaffProfile.objects.filter(user=request.user).first()
    today = timezone.localdate()
    sales_today = Sale.objects.visible_to(request.user).filter(created_at__date=today).count()
    pending_feedback = None
    if request.user.is_staff and request.user.has_perm("sales.view_feedback"):
        pending_feedback = Feedback.objects.filter(status=Feedback.Status.NEW).count()
    return render(
        request,
        "sales/account_home.html",
        {"profile": profile, "sales_today": sales_today, "pending_feedback": pending_feedback},
    )


@require_http_methods(["GET", "POST"])
@login_required
@permission_required("sales.view_sale", raise_exception=True)
def account_profile(request):
    if request.method == "POST":
        form = StaffProfileForm(request.POST)
        if form.is_valid():
            StaffProfile.objects.update_or_create(
                user=request.user,
                defaults={"display_name": form.cleaned_data["display_name"]},
            )
            return redirect("account_home")
    else:
        profile = StaffProfile.objects.filter(user=request.user).first()
        initial = {"display_name": profile.display_name} if profile else None
        form = StaffProfileForm(initial=initial)
    return render(request, "sales/account_profile.html", {"form": form})


@require_safe
@login_required
@permission_required("sales.view_stockbalance", raise_exception=True)
def account_stock(request):
    products = Product.objects.select_related("category").annotate(
        available_quantity=Coalesce("stock_balance__quantity", 0, output_field=IntegerField())
    )
    return render(request, "sales/account_stock.html", {"products": products})


@require_http_methods(["GET", "POST"])
@login_required
@permission_required(("sales.add_stockmovement", "sales.view_stockmovement"), raise_exception=True)
def stock_receipt(request):
    if request.method == "POST":
        form = StockReceiptForm(request.POST)
        if form.is_valid():
            try:
                receive_stock(
                    request_id=form.cleaned_data["request_id"],
                    product_id=form.cleaned_data["product"].pk,
                    quantity=form.cleaned_data["quantity"],
                    employee=request.user,
                )
            except Product.DoesNotExist:
                form.add_error("product", "Позиция меню больше недоступна.")
            except ValidationError as error:
                form.add_error(None, error)
            else:
                messages.success(request, "Поступление учтено.")
                return redirect("stock_receipt")
    else:
        form = StockReceiptForm(initial={"request_id": uuid4()})
    recent_receipts = StockMovement.objects.filter(kind=StockMovement.Kind.RECEIPT)
    recent_receipts = recent_receipts.select_related("product", "received_by")[:20]
    return render(
        request, "sales/stock_receipt.html", {"form": form, "recent_receipts": recent_receipts}
    )


@require_http_methods(["GET", "POST"])
@login_required
@permission_required(("sales.add_sale", "sales.view_sale"), raise_exception=True)
def sale_register(request):
    if request.method == "POST":
        form = SaleRegistrationForm(request.POST)
        if form.is_valid():
            try:
                sale = register_sale(
                    quoted_cents=form.cleaned_data["quoted_cents"],
                    request_id=form.cleaned_data["request_id"],
                    product_id=form.cleaned_data["product"].pk,
                    quantity=form.cleaned_data["quantity"],
                    cashier=request.user,
                )
            except Product.DoesNotExist:
                form.add_error("product", "Позиция меню больше недоступна.")
            except ValidationError as error:
                form.add_error("quantity", error)
            else:
                return redirect("sale_detail", pk=sale.pk)
    else:
        form = SaleRegistrationForm(initial={"request_id": uuid4()})
    return render(request, "sales/sale_register.html", {"form": form})


@require_safe
@login_required
@permission_required("sales.view_sale", raise_exception=True)
def sale_detail(request, pk):
    sales = Sale.objects.visible_to(request.user).prefetch_related("lines__product")
    sale = get_object_or_404(sales, pk=pk)
    return render(request, "sales/sale_detail.html", {"sale": sale})
