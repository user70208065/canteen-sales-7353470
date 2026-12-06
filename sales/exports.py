from io import BytesIO

from django.contrib.auth.decorators import login_required, permission_required
from django.http import HttpResponse, HttpResponseBadRequest
from django.views.decorators.http import require_safe
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .reporting import report_period_form, sales_summary


XLSX_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
INVALID_OFFICE_CHARACTERS = {code: None for code in range(32) if code not in (9, 10, 13)}


def office_text(value):
    return value.translate(INVALID_OFFICE_CHARACTERS)


def add_excel_row(sheet, values):
    sheet.append([office_text(value) if isinstance(value, str) else value for value in values])
    for cell, value in zip(sheet[sheet.max_row], values):
        if isinstance(value, str):
            cell.data_type = "s"


def format_excel_sheet(sheet, widths):
    sheet.sheet_view.showGridLines = False
    sheet.freeze_panes = "A2"
    for index, width in enumerate(widths, 1):
        sheet.column_dimensions[get_column_letter(index)].width = width
    for cell in sheet[1]:
        cell.font = Font(name="Arial", bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="25583D")
        cell.alignment = Alignment(wrap_text=True, vertical="center")
    sheet.row_dimensions[1].height = 24


def render_xlsx(summary, period):
    workbook = Workbook()
    overview = workbook.active
    overview.title = "Сводка"
    for row in (
        ("Отчёт о продажах", None), ("Дата с", period["start"]), ("Дата по", period["end"]),
        ("Чеков", summary["sale_count"]), ("Порций", summary["quantity"]),
        ("Выручка, руб.", summary["revenue"]),
    ):
        add_excel_row(overview, row)
    format_excel_sheet(overview, (28, 20))
    for position in ("B2", "B3"):
        overview[position].number_format = "dd.mm.yyyy"
    overview["B6"].number_format = "#,##0.00"

    items = workbook.create_sheet("По блюдам")
    add_excel_row(items, ("Категория", "Блюдо", "Порций", "Выручка, руб."))
    for item in summary["items"]:
        add_excel_row(items, (item["category"], item["name"], item["quantity"], item["revenue"]))
        items.cell(items.max_row, 4).number_format = "#,##0.00"
    format_excel_sheet(items, (26, 36, 14, 20))

    categories = workbook.create_sheet("По категориям")
    add_excel_row(categories, ("Категория", "Порций", "Выручка, руб."))
    for item in summary["categories"]:
        add_excel_row(categories, (item["name"], item["quantity"], item["revenue"]))
        categories.cell(categories.max_row, 3).number_format = "#,##0.00"
    format_excel_sheet(categories, (28, 14, 20))

    output = BytesIO()
    workbook.save(output)
    return output.getvalue()


def attachment(data, file_type, media_type):
    response = HttpResponse(data, content_type=media_type)
    response["Content-Disposition"] = f'attachment; filename="sales-report.{file_type}"'
    response["Cache-Control"] = "private, no-store"
    return response


@require_safe
@login_required
@permission_required("sales.view_sale", raise_exception=True)
def sale_report_xlsx(request):
    form = report_period_form(request.GET)
    if not form.is_valid():
        return HttpResponseBadRequest("Проверьте даты отчёта.")
    period = form.cleaned_data
    return attachment(render_xlsx(sales_summary(request.user, period), period), "xlsx", XLSX_MIME)
