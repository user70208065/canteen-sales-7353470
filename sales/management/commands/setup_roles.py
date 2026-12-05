from django.core.management.base import BaseCommand

from sales.roles import configure_role_groups


class Command(BaseCommand):
    help = "Настраивает группы и права администратора, менеджера и кассира."

    def handle(self, *args, **options):
        groups = configure_role_groups()
        self.stdout.write(f"Настроено групп: {len(groups)}.")
