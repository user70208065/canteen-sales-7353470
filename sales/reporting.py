from decimal import Decimal
from urllib.parse import urlencode

from django import forms
from django.contrib.auth.decorators import login_required, permission_required
from django.core.paginator import Paginator
from django.db.models import Sum
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_safe

from .models import Sale, SaleLine


class SalesPeriodForm(forms.Form):
    start = forms.DateField(
        label="Дата с", required=False,
        widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
    )
    end = forms.DateField(
        label="Дата по", required=False,
        widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
    )

    def clean(self):
        data = super().clean()
        start, end = data.get("start"), data.get("end")
        if start and end and start > end:
            self.add_error("end", "Конечная дата должна быть не раньше начальной.")
        return data


def sales_for_period(user, period):
    sales = Sale.objects.visible_to(user)
    start, end = period.get("start"), period.get("end")
    if start:
        sales = sales.filter(created_at__date__gte=start)
    if end:
        sales = sales.filter(created_at__date__lte=end)
    return sales


def period_query(period):
    return urlencode({name: value.isoformat() for name, value in period.items() if value})


def report_period_form(query):
    if "start" not in query and "end" not in query:
        today = timezone.localdate().isoformat()
        query = {"start": today, "end": today}
    return SalesPeriodForm(query)


def sales_summary(user, period):
    sales = sales_for_period(user, period)
    prices = (
        SaleLine.objects.filter(sale__in=sales).order_by()
        .values("unit_price").annotate(quantity=Sum("quantity"))
    )
    quantity = 0
    revenue = Decimal("0.00")
    for row in prices:
        quantity += row["quantity"]
        revenue += row["unit_price"] * row["quantity"]
    return {"sale_count": sales.count(), "quantity": quantity, "revenue": revenue}


@require_safe
@login_required
@permission_required("sales.view_sale", raise_exception=True)
def sale_report(request):
    form = report_period_form(request.GET)
    summary = sales_summary(request.user, form.cleaned_data) if form.is_valid() else None
    return render(
        request, "sales/sale_report.html", {"form": form, "summary": summary}
    )


@require_safe
@login_required
@permission_required("sales.view_sale", raise_exception=True)
def sale_history(request):
    form = SalesPeriodForm(request.GET)
    valid = form.is_valid()
    sales = (
        sales_for_period(request.user, form.cleaned_data).select_related("cashier")
        .prefetch_related("lines")
        if valid else Sale.objects.none()
    )
    page = Paginator(sales, 25).get_page(request.GET.get("page"))
    query = period_query(form.cleaned_data) if valid else ""
    return render(
        request, "sales/sale_history.html", {"form": form, "page": page, "period_query": query}
    )
