"""Initialize the database and serve the Timeweb deployment."""

import os

from django.core.management import call_command

from canteen import serve


def main():
    call_command("migrate", interactive=False)
    roles = ("ADMIN", "MANAGER", "CASHIER")
    if all(os.environ.get(f"CANTEEN_DEMO_{role}_PASSWORD") for role in roles):
        call_command("seed_acceptance")
    else:
        call_command("setup_roles")
    serve.main()


if __name__ == "__main__":
    main()
