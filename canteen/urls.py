from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import path
from django.views.generic import TemplateView

from sales import documents, exports, feedback, pos, reporting, views


urlpatterns = [
    path("admin/", admin.site.urls),
    path("", views.home, name="home"),
    path("about/", TemplateView.as_view(template_name="sales/about.html"), name="about"),
    path("hours/", TemplateView.as_view(template_name="sales/hours.html"), name="working_hours"),
    path("help/", TemplateView.as_view(template_name="sales/help.html"), name="help"),
    path("contacts/", TemplateView.as_view(template_name="sales/contacts.html"), name="contacts"),
    path("faq/", TemplateView.as_view(template_name="sales/faq.html"), name="faq"),
    path("menu/available/", views.menu_available, name="menu_available"),
    path("menu/categories/", views.menu_categories, name="menu_categories"),
    path("menu/categories/<int:pk>/", views.menu_category, name="menu_category"),
    path("menu/dishes/<int:pk>/", views.menu_product, name="menu_product"),
    path("feedback/", feedback.feedback_create, name="feedback"),
    path("feedback/received/", feedback.feedback_received, name="feedback_received"),
    path(
        "login/",
        views.StaffLoginView.as_view(),
        name="login",
    ),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("account/start/", views.account_entry, name="account_entry"),
    path("account/", views.account_home, name="account_home"),
    path("account/profile/", views.account_profile, name="account_profile"),
    path("account/pos/", pos.emulator, name="pos_emulator"),
    path("api/pos/v1/receipts/", pos.receive_receipt, name="pos_receive_receipt"),
    path("account/sales/", reporting.sale_history, name="sale_history"),
    path("account/sales/report/", reporting.sale_report, name="sale_report"),
    path("account/sales/report/xlsx/", exports.sale_report_export, {"file_type": "xlsx"}, name="sale_report_xlsx"),
    path("account/sales/report/docx/", exports.sale_report_export, {"file_type": "docx"}, name="sale_report_docx"),
    path("account/documents/", documents.document_list, name="document_list"),
    path("account/documents/upload/", documents.document_upload, name="document_upload"),
    path("account/documents/<int:pk>/download/", documents.document_download, name="document_download"),
    path("account/stock/", views.account_stock, name="account_stock"),
    path("account/stock/receive/", views.stock_receipt, name="stock_receipt"),
    path("sales/new/", views.sale_register, name="sale_register"),
    path("sales/<int:pk>/", views.sale_detail, name="sale_detail"),
]
