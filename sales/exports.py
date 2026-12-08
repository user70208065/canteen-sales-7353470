from io import BytesIO

from django.contrib.auth.decorators import login_required, permission_required
from django.http import HttpResponse, HttpResponseBadRequest
from django.views.decorators.http import require_safe

from .reporting import report_period_form, sales_summary


XLSX_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
INVALID_OFFICE_CHARACTERS = {code: None for code in range(32) if code not in (9, 10, 13)}


def office_text(value):
    return value.translate(INVALID_OFFICE_CHARACTERS)


def add_excel_row(sheet, values):
    sheet.append([office_text(value) if isinstance(value, str) else value for value in values])
    for cell, value in zip(sheet[sheet.max_row], values):
        if isinstance(value, str):
            cell.data_type = "s"


def format_excel_sheet(sheet, widths):
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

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
    from openpyxl import Workbook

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


def money_text(value):
    return f"{value:.2f}".replace(".", ",")


def add_docx_table(report, labels, rows, widths):
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement
    from docx.shared import Mm, Pt

    table = report.add_table(rows=1, cols=len(labels))
    table.style = "Table Grid"
    table.autofit = False
    for column, width in zip(table.columns, widths):
        column.width = Mm(width)
    table.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
    for index, values in enumerate((labels, *rows)):
        row = table.rows[0] if index == 0 else table.add_row()
        for column, (cell, value, width) in enumerate(zip(row.cells, values, widths)):
            cell.width = Mm(width)
            paragraph = cell.paragraphs[0]
            paragraph.paragraph_format.space_after = Pt(3)
            if column >= len(labels) - 2 and index > 0:
                paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            run = paragraph.add_run(office_text(str(value)))
            run.bold = index == 0
            run.font.size = Pt(11)


def render_docx(summary, period):
    from docx import Document
    from docx.shared import Mm, Pt, RGBColor

    report = Document()
    section = report.sections[0]
    section.page_width, section.page_height = Mm(210), Mm(297)
    section.left_margin = section.right_margin = Mm(22)
    for name, size in (("Normal", 14), ("Heading 1", 18), ("Heading 2", 14)):
        font = report.styles[name].font
        font.name = "Times New Roman"
        font.size = Pt(size)
        font.color.rgb = RGBColor(0, 0, 0)

    report.add_heading("Отчёт о продажах", level=1)
    start = period["start"].strftime("%d.%m.%Y") if period["start"] else "с первой продажи"
    end = period["end"].strftime("%d.%m.%Y") if period["end"] else "по последнюю продажу"
    report.add_paragraph(f"Начало периода: {start}. Окончание: {end}.")
    report.add_paragraph(f"Чеков: {summary['sale_count']}. Порций: {summary['quantity']}.")
    report.add_paragraph(f"Выручка: {money_text(summary['revenue'])} руб.")

    if summary["items"]:
        report.add_heading("По блюдам", level=2)
        rows = (
            (item["category"], item["name"], item["quantity"], money_text(item["revenue"]))
            for item in summary["items"]
        )
        add_docx_table(report, ("Категория", "Блюдо", "Порций", "Выручка, руб."), rows, (40, 68, 22, 36))
        report.add_heading("По категориям", level=2)
        rows = (
            (item["name"], item["quantity"], money_text(item["revenue"]))
            for item in summary["categories"]
        )
        add_docx_table(report, ("Категория", "Порций", "Выручка, руб."), rows, (94, 24, 48))
    else:
        report.add_paragraph("За выбранный период нет проданных позиций.")

    output = BytesIO()
    report.save(output)
    return output.getvalue()


def attachment(data, file_type, media_type):
    response = HttpResponse(data, content_type=media_type)
    response["Content-Disposition"] = f'attachment; filename="sales-report.{file_type}"'
    response["Cache-Control"] = "private, no-store"
    return response


@require_safe
@login_required
@permission_required("sales.view_sale", raise_exception=True)
def sale_report_export(request, file_type):
    form = report_period_form(request.GET)
    if not form.is_valid():
        return HttpResponseBadRequest("Проверьте даты отчёта.")
    period = form.cleaned_data
    render, media_type = {
        "xlsx": (render_xlsx, XLSX_MIME), "docx": (render_docx, DOCX_MIME),
    }[file_type]
    return attachment(render(sales_summary(request.user, period), period), file_type, media_type)
