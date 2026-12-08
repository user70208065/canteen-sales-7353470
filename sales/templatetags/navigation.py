from django import template
from django.urls import reverse


register = template.Library()

LABELS = {
    "home": "Главная",
    "menu_categories": "Категории блюд",
    "menu_category": "Категория",
    "menu_product": "Карточка блюда",
    "menu_available": "Блюда в наличии",
    "about": "О столовой",
    "working_hours": "Режим работы",
    "contacts": "Контакты",
    "help": "Справка",
    "faq": "Частые вопросы",
    "feedback": "Обратная связь",
    "feedback_received": "Обращение принято",
    "login": "Вход",
    "account_home": "Личный кабинет",
    "account_profile": "Профиль",
    "sale_history": "История продаж",
    "sale_report": "Отчёт о продажах",
    "document_upload": "Загрузка документа",
    "document_list": "Документы",
    "stock_receipt": "Поступление порций",
    "account_stock": "Остатки",
    "sale_register": "Регистрация продажи",
    "pos_emulator": "Учебная касса",
    "sale_detail": "Чек",
}
PARENT_SECTIONS = {
    "menu_category": "menu_categories",
    "menu_product": "menu_categories",
    "feedback_received": "feedback",
    "account_profile": "account_home",
    "sale_history": "account_home",
    "sale_report": "sale_history",
    "document_upload": "document_list",
    "document_list": "account_home",
    "stock_receipt": "account_home",
    "account_stock": "account_home",
    "sale_register": "account_home",
    "pos_emulator": "account_home",
    "sale_detail": "account_home",
}


def page_link(route):
    return {"label": LABELS[route], "url": reverse(route)}


@register.inclusion_tag("sales/breadcrumbs.html", takes_context=True)
def breadcrumbs(context):
    request = context.get("request")
    match = getattr(request, "resolver_match", None)
    route = getattr(match, "url_name", None)
    if route not in LABELS:
        return {"crumbs": []}

    crumbs = [page_link("home")] if route != "home" else []
    parents = []
    parent = PARENT_SECTIONS.get(route)
    while parent:
        parents.append(page_link(parent))
        parent = PARENT_SECTIONS.get(parent)
    crumbs.extend(reversed(parents))
    current = LABELS[route]
    if route == "menu_category":
        current = context["selected_category"].name
    elif route == "menu_product":
        product = context["product"]
        crumbs.append({
            "label": product.category.name,
            "url": reverse("menu_category", args=[product.category_id]),
        })
        current = product.name
    elif route == "sale_detail":
        current = f"Чек №{context['sale'].pk}"

    crumbs.append({"label": current})
    return {"crumbs": crumbs}
