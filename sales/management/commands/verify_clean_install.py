from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from http.client import HTTPConnection
from wsgiref.simple_server import make_server

from django.core.handlers.wsgi import WSGIHandler
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.urls import reverse

from sales.models import Feedback, Sale, StockBalance


def verify_menu_over_http():
    with make_server("127.0.0.1", 0, WSGIHandler()) as server:
        server.timeout = 10
        with ThreadPoolExecutor(max_workers=1) as executor:
            request = executor.submit(server.handle_request)
            client = HTTPConnection("127.0.0.1", server.server_port, timeout=10)
            try:
                client.request("GET", reverse("home"))
                response = client.getresponse()
                html = response.read().decode("utf-8")
            finally:
                client.close()
                request.result(timeout=12)
        if response.status != 200 or "Борщ со сметаной" not in html:
            raise CommandError(f"Проверка учебного меню не прошла. HTTP {response.status}.")


class Command(BaseCommand):
    help = "Устанавливает и проверяет сервис на настроенной пустой учебной базе PostgreSQL."
    requires_system_checks = []

    def handle(self, *args, **options):
        if connection.vendor != "postgresql":
            raise CommandError("Настройте отдельную пустую базу PostgreSQL.")
        if connection.introspection.table_names():
            raise CommandError("База уже содержит таблицы. Для проверки нужна отдельная пустая база.")

        call_command("check", stdout=self.stdout)
        call_command("migrate", interactive=False, stdout=self.stdout)
        call_command("seed_acceptance", stdout=self.stdout)
        call_command("seed_acceptance", stdout=self.stdout)
        sales = list(Sale.objects.prefetch_related("lines"))
        revenue = sum((sale.total for sale in sales), Decimal("0.00"))
        balances = dict(StockBalance.objects.values_list("product__name", "quantity"))
        if len(sales) != 2 or revenue != Decimal("245.00") or Feedback.objects.count() != 1:
            raise CommandError("Не совпали контрольные продажи, выручка или число обращений.")
        if balances != {"Борщ со сметаной": 6, "Морс ягодный": 9}:
            raise CommandError("Не совпали контрольные остатки.")
        tables = [name for name in connection.introspection.table_names() if name.startswith("sales_")]
        if len(tables) < 10:
            raise CommandError("После установки создано меньше десяти предметных таблиц.")
        verify_menu_over_http()
        self.stdout.write(self.style.SUCCESS(
            f"Установка проверена. Предметных таблиц: {len(tables)}. Меню HTTP 200."
        ))
