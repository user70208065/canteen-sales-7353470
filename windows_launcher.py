import argparse
from contextlib import contextmanager
import json
import msvcrt
import os
from pathlib import Path
from secrets import token_urlsafe
import webbrowser

from django.core.management import call_command
from waitress import create_server


APP_NAME = "CanteenSales7353470"
LOOPBACK = "127.0.0.1"


@contextmanager
def lock_profile(profile):
    with (profile / "app.lock").open("a+b") as lock:
        if lock.tell() == 0:
            lock.write(b"\0")
            lock.flush()
        lock.seek(0)
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as error:
            raise RuntimeError("Сервис уже запущен для этого профиля.") from error
        yield


def write_text_atomically(path, value):
    pending = path.with_suffix(path.suffix + ".pending")
    pending.write_text(value, encoding="utf-8")
    pending.replace(path)


def prepare_settings(profile):
    secret = profile / "secret.key"
    if not secret.exists():
        write_text_atomically(secret, token_urlsafe(48))
    # The web deployment can use PostgreSQL. The desktop process uses its own database.
    os.environ.pop("DATABASE_URL", None)
    os.environ.pop("POSTGRES_DB", None)
    os.environ["DJANGO_DEBUG"] = "1"
    os.environ["DJANGO_SETTINGS_MODULE"] = "canteen.windows_settings"
    os.environ["CANTEEN_DESKTOP_DATA_DIR"] = str(profile)


def prepare_database(profile):
    from sales.management.commands.seed_demo_users import DEMO_ACCOUNTS

    call_command("migrate", interactive=False, verbosity=0)
    initialized = profile / "demo-initialized"
    credentials = profile / "demo-accounts.json"
    if not initialized.exists():
        accounts = tuple(DEMO_ACCOUNTS.values())
        if credentials.exists():
            passwords = json.loads(credentials.read_text(encoding="utf-8"))
        else:
            passwords = {login: token_urlsafe(15) for login, _ in accounts}
            write_text_atomically(credentials, json.dumps(passwords, indent=2) + "\n")
        try:
            for login, variable in accounts:
                os.environ[variable] = passwords[login]
            call_command("seed_acceptance", verbosity=0)
        finally:
            for _, variable in accounts:
                os.environ.pop(variable, None)
        initialized.touch()
    return credentials


def main():
    parser = argparse.ArgumentParser(description="Локальный запуск учебного сервиса столовой.")
    parser.add_argument("--no-browser", action="store_true", help="Не открывать браузер автоматически.")
    arguments = parser.parse_args()
    default_root = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    profile = Path(os.environ.get("CANTEEN_DESKTOP_DATA_DIR", default_root / APP_NAME)).resolve()
    profile.mkdir(parents=True, exist_ok=True)

    with lock_profile(profile):
        prepare_settings(profile)
        from canteen.wsgi import application

        credentials = prepare_database(profile)
        server = create_server(application, host=LOOPBACK, port=0, max_request_body_size=3 * 1024 * 1024)
        url = f"http://{LOOPBACK}:{server.effective_port}/"
        print(f"Сервис столовой: {url}", flush=True)
        print(f"Учебные учётные записи: {credentials}", flush=True)
        print("Для остановки нажмите Ctrl+C в этом окне.", flush=True)
        if not arguments.no_browser:
            webbrowser.open(url)
        try:
            server.run()
        finally:
            server.close()


if __name__ == "__main__":
    main()
