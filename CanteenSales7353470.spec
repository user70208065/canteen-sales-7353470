# -*- mode: python ; coding: utf-8 -*-
import os
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules


ROOT = Path(SPECPATH)
os.environ["DJANGO_SETTINGS_MODULE"] = "canteen.settings"
os.environ["DJANGO_DEBUG"] = "1"
os.environ.pop("POSTGRES_DB", None)
os.environ.pop("DATABASE_URL", None)

assets = [
    (str(ROOT / "templates"), "templates"),
    (str(ROOT / "sales/templates"), "sales/templates"),
    (str(ROOT / "sales/static"), "sales/static"),
]
assets += collect_data_files("tzdata")
imports = [
    "canteen.windows_settings",
    "django.db.backends.sqlite3.base",
    "whitenoise.middleware",
]
imports += collect_submodules("sales.management")
imports += collect_submodules("sales.migrations")

analysis = Analysis(
    [str(ROOT / "windows_launcher.py")],
    pathex=[str(ROOT)],
    datas=assets,
    hiddenimports=imports,
    excludes=[
        "django.contrib.gis",
        "django.db.backends.mysql",
        "django.db.backends.oracle",
        "django.db.backends.postgresql",
        "psycopg",
        "psycopg_binary",
    ],
)

# A one-file launch extracts every data file. Keep the message catalogs used by the desktop UI.
def include_desktop_data(name):
    path = Path(name)
    if path.parent == Path(".") and name.startswith("db."):
        return False
    if path.suffix.lower() in {".db", ".sqlite", ".sqlite3"}:
        return False
    if path.parts[0] == "django" and path.parent.name == "LC_MESSAGES":
        return path.suffix == ".mo" and path.parent.parent.name in {"ru", "en"}
    return True


# Exclude only the project's test modules, matched by full import name.
test_modules = {
    f"sales.{source.stem}" for source in (ROOT / "sales").glob("*.py")
    if source.stem == "tests" or source.stem.startswith("test_")
}
analysis.pure = [entry for entry in analysis.pure if entry[0] not in test_modules]
analysis.datas = [entry for entry in analysis.datas if include_desktop_data(entry[0])]

archive = PYZ(analysis.pure)
EXE(
    archive,
    analysis.scripts,
    analysis.binaries,
    analysis.datas,
    name="CanteenSales7353470",
    console=True,
    upx=False,
)
