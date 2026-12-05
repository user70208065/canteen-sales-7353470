from uuid import uuid4

from django.contrib.auth.decorators import login_required, permission_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_safe

from .demo_data import DEMO_MENU
from .forms import SaleRegistrationForm, StaffProfileForm
from .models import Product, Sale, StaffProfile
from .services import register_sale


@require_safe
def home(request):
    return render(request, "sales/home.html", {"menu_items": DEMO_MENU})


@require_safe
@login_required
def account_entry(request):
    if request.user.has_perms(("sales.add_sale", "sales.view_sale")):
        return redirect("sale_register")
    if request.user.has_perm("sales.view_sale"):
        return redirect("account_home")
    return redirect("home")


@require_safe
@login_required
@permission_required("sales.view_sale", raise_exception=True)
def account_home(request):
    profile = StaffProfile.objects.filter(user=request.user).first()
    return render(request, "sales/account_home.html", {"profile": profile})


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


@require_http_methods(["GET", "POST"])
@login_required
@permission_required(("sales.add_sale", "sales.view_sale"), raise_exception=True)
def sale_register(request):
    if request.method == "POST":
        form = SaleRegistrationForm(request.POST)
        if form.is_valid():
            try:
                sale = register_sale(
                    request_id=form.cleaned_data["request_id"],
                    product_id=form.cleaned_data["product"].pk,
                    quantity=form.cleaned_data["quantity"],
                    cashier=request.user,
                )
            except Product.DoesNotExist:
                form.add_error("product", "Позиция меню больше недоступна.")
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
