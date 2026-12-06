from django.contrib.auth.models import Group, Permission
from django.db import transaction


ADMIN = "Администратор"
MANAGER = "Менеджер"
CASHIER = "Кассир"

CATALOG_READ = {"view_category", "view_product"}
SALES_READ = {"view_sale", "view_saleline"}
TEAM_SALES_READ = SALES_READ | {"view_all_sales"}
STOCK_RECEIPT = {"add_stockmovement", "view_stockmovement"}
DOCUMENT_UPLOAD = {"add_document", "view_document"}
ROLE_PERMISSIONS = {
    ADMIN: CATALOG_READ | TEAM_SALES_READ | STOCK_RECEIPT | DOCUMENT_UPLOAD | {
        "add_category", "change_category", "add_product", "change_product", "view_stockbalance",
        "view_feedback", "change_feedback",
        "add_canteensettings", "change_canteensettings", "view_canteensettings",
        "view_all_documents",
    },
    MANAGER: CATALOG_READ | TEAM_SALES_READ | STOCK_RECEIPT | DOCUMENT_UPLOAD | {"view_stockbalance"},
    CASHIER: CATALOG_READ | SALES_READ | {"add_sale"},
}


@transaction.atomic
def configure_role_groups():
    permissions = Permission.objects.filter(content_type__app_label="sales")
    permissions_by_code = {permission.codename: permission for permission in permissions}
    groups = {}
    for role, codes in ROLE_PERMISSIONS.items():
        group, _ = Group.objects.get_or_create(name=role)
        group.permissions.set([permissions_by_code[code] for code in sorted(codes)])
        groups[role] = group
    return groups
