"""Exercise the standalone Windows build through its normal HTTP routes."""

import argparse
from contextlib import closing, contextmanager
from decimal import Decimal
from html.parser import HTMLParser
from http.cookiejar import CookieJar
from io import BytesIO
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from urllib.error import HTTPError
from urllib.parse import urlencode, urlparse
from urllib.request import HTTPCookieProcessor, ProxyHandler, Request, build_opener
from xml.etree import ElementTree
from zipfile import ZipFile


class HiddenInputs(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.values = {}
        self.feed(html)

    def handle_starttag(self, tag, attributes):
        if tag == "input":
            attrs = dict(attributes)
            if attrs.get("type") == "hidden" and attrs.get("name") and "value" in attrs:
                self.values[attrs["name"]] = attrs["value"]


class BrowserSession:
    def __init__(self, url):
        self.url = url
        self.opener = build_opener(ProxyHandler({}), HTTPCookieProcessor(CookieJar()))

    def request(self, path, values=None, status=200):
        address = self.url + path.lstrip("/")
        body = None if values is None else urlencode(values).encode()
        request = Request(address, data=body, headers={"Referer": address})
        try:
            response = self.opener.open(request, timeout=15)
        except HTTPError as error:
            response = error
        with response:
            assert response.status == status, (path, response.status, response.url)
            return response.url, response.headers, response.read()

    def get_html(self, path, status=200):
        return self.request(path, status=status)[2].decode("utf-8")

    def submit(self, path, values):
        hidden = HiddenInputs(self.get_html(path)).values
        assert "csrfmiddlewaretoken" in hidden, path
        return self.request(path, {**hidden, **values})

    def login(self, name, password):
        url, _, _ = self.submit("/login/", {"username": name, "password": password})
        assert urlparse(url).path in {"/account/", "/sales/new/"}, name


def clean_environment(work):
    system = Path(os.environ["SystemRoot"])
    env = {
        key: value for key, value in os.environ.items()
        if not key.upper().startswith((
            "PYTHON", "VIRTUAL_ENV", "DJANGO_", "POSTGRES_", "DATABASE_URL", "CANTEEN_",
            "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY",
        ))
    }
    env.update({
        "PATH": os.pathsep.join((str(system / "System32"), str(system))),
        "PYTHONIOENCODING": "utf-8",
        "CANTEEN_DESKTOP_DATA_DIR": str(work / "profile"),
        "TEMP": str(work),
        "TMP": str(work),
        "NO_PROXY": "127.0.0.1,localhost",
    })
    return env


@contextmanager
def launch(executable, work, env, sequence):
    output = work / f"startup-{sequence}.log"
    with output.open("wb") as log:
        process = subprocess.Popen(
            [str(executable), "--no-browser"], cwd=executable.parent, env=env,
            stdout=log, stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW,
        )
        try:
            # A cold PyInstaller extraction can exceed a minute on a busy disk.
            timeout_seconds = 300
            deadline = monotonic() + timeout_seconds
            while monotonic() < deadline:
                text = output.read_text(encoding="utf-8", errors="replace")
                address = re.search(r"http://127\.0\.0\.1:\d+/", text)
                if address:
                    break
                if process.poll() is not None:
                    raise RuntimeError(text)
                sleep(0.2)
            else:
                raise RuntimeError(f"EXE не сообщил локальный адрес за {timeout_seconds} с.\n{text}")
            yield address[0]
        finally:
            if process.poll() is None:
                taskkill = Path(env["SYSTEMROOT"]) / "System32/taskkill.exe"
                subprocess.run(
                    [str(taskkill), "/PID", str(process.pid), "/T", "/F"],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                )
                process.wait(timeout=15)


def stock_and_sales(database):
    with closing(sqlite3.connect(database)) as db:
        product, price, stock = db.execute(
            """SELECT product.id, product.price, balance.quantity
            FROM sales_product AS product
            JOIN sales_stockbalance AS balance ON balance.product_id = product.id
            WHERE product.name = ?""",
            ("Борщ со сметаной",),
        ).fetchone()
        sales = db.execute("SELECT COUNT(*) FROM sales_sale").fetchone()[0]
    return product, Decimal(str(price)), stock, sales


def verify_export(session, kind, receipts, total):
    _, headers, contents = session.request(f"/account/sales/report/{kind}/?start=&end=")
    assert f"sales-report.{kind}" in headers["Content-Disposition"]
    with ZipFile(BytesIO(contents)) as office:
        assert office.testzip() is None
        if kind == "xlsx":
            sheet = ElementTree.fromstring(office.read("xl/worksheets/sheet1.xml"))
            ns = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
            count_value = sheet.find(".//s:c[@r='B4']/s:v", ns).text
            total_value = sheet.find(".//s:c[@r='B6']/s:v", ns).text
            assert int(count_value) == receipts and Decimal(total_value) == total
        else:
            root = ElementTree.fromstring(office.read("word/document.xml"))
            text = " ".join(node.text or "" for node in root.iter()
                            if node.tag.endswith("}t"))
            assert f"Чеков: {receipts}." in text
            assert f"Выручка: {total:.2f}".replace(".", ",") in text


def verify(executable, work):
    clean = work / "Чистая папка"
    clean.mkdir()
    copy = clean / executable.name
    shutil.copy2(executable, copy)
    env = clean_environment(work)
    profile = Path(env["CANTEEN_DESKTOP_DATA_DIR"])
    database = profile / "canteen.sqlite3"
    with launch(copy, work, env, 1) as address:
        guest = BrowserSession(address)
        home = guest.get_html("/")
        assert "Борщ со сметаной" in home
        assert "Войти" in home
        guest.request("/static/sales/home.css")
        assert urlparse(guest.request("/account/")[0]).path == "/login/"

        accounts = json.loads((profile / "demo-accounts.json").read_text(encoding="utf-8"))
        roles = {}
        for role in ("admin", "cashier", "manager"):
            roles[role] = BrowserSession(address)
            roles[role].login("demo-" + role, accounts["demo-" + role])
        admin, cashier, manager = (roles[key] for key in ("admin", "cashier", "manager"))
        assert "Выйти" in admin.get_html("/admin/")
        admin.request("/static/admin/css/base.css")
        assert "Остатки" in manager.get_html("/account/stock/")
        cashier.get_html("/account/stock/", status=403)
        product, price, before, initial_count = stock_and_sales(database)
        assert (before, initial_count) == (6, 2)

        sale_url, _, receipt = cashier.submit("/sales/new/", {"product": product, "quantity": 1})
        receipt_path = urlparse(sale_url).path
        assert re.fullmatch(r"/sales/\d+/", receipt_path)
        assert "Продажа записана" in receipt.decode("utf-8")
        assert stock_and_sales(database)[2:] == (5, 3)
        total = Decimal("245.00") + price
        assert f"{total:.2f}".replace(".", ",") in manager.get_html("/account/sales/report/?start=&end=")
        for kind in ("xlsx", "docx"):
            verify_export(manager, kind, 3, total)

    with launch(copy, work, env, 2) as address:
        assert stock_and_sales(database)[2:] == (5, 3)
        cashier = BrowserSession(address)
        cashier.login("demo-cashier", accounts["demo-cashier"])
        assert "Продажа записана" in cashier.get_html(receipt_path)

    return {
        "platform": "Windows x64",
        "roles": ["администратор", "кассир", "менеджер"],
        "stock_before": 6,
        "stock_after": 5,
        "receipts_after_restart": 3,
        "export_formats": ["XLSX", "DOCX"],
        "export_revenue": str(total),
        "isolated_executable": True,
    }


def main():
    parser = argparse.ArgumentParser(description="Проверка готового CanteenSales7353470.exe.")
    parser.add_argument("executable", type=Path, help="Путь к проверяемому EXE.")
    parser.add_argument("--work-dir", type=Path, help="Каталог для временных файлов проверки.")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="canteen-check-", dir=args.work_dir) as temp:
        result = verify(args.executable.resolve(strict=True), Path(temp))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
