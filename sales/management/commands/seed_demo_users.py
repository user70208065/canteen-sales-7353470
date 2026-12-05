import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from sales.roles import ADMIN, CASHIER, MANAGER, configure_role_groups


DEMO_ACCOUNTS = {
    ADMIN: ("demo-admin", "CANTEEN_DEMO_ADMIN_PASSWORD"),
    MANAGER: ("demo-manager", "CANTEEN_DEMO_MANAGER_PASSWORD"),
    CASHIER: ("demo-cashier", "CANTEEN_DEMO_CASHIER_PASSWORD"),
}


class Command(BaseCommand):
    help = "Создаёт учебные учётные записи с паролями из среды запуска."

    @transaction.atomic
    def handle(self, *args, **options):
        groups = configure_role_groups()
        users = get_user_model().objects
        created = 0
        for role, (username, password_name) in DEMO_ACCOUNTS.items():
            staff = role == ADMIN
            account = users.filter(username=username).first()
            if account is not None:
                if (
                    account.is_superuser
                    or account.is_staff != staff
                    or set(account.groups.values_list("name", flat=True)) != {role}
                    or account.user_permissions.exists()
                ):
                    raise CommandError(f"Имя {username} уже используется другой записью.")
                continue

            password = os.environ.get(password_name, "")
            if len(password) < 12:
                raise CommandError(f"Задайте {password_name} длиной не менее 12 символов.")
            account = users.create_user(username=username, password=password, is_staff=staff)
            account.groups.add(groups[role])
            created += 1

        self.stdout.write(f"Создано учебных учётных записей: {created}.")
