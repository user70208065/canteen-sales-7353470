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

# Django's generic hook can discover databases, including the training snapshot.
analysis.datas = [
    (name, source, kind)
    for name, source, kind in analysis.datas
    if not (
        (Path(name).parent == Path(".") and name.startswith("db."))
        or Path(name).suffix.lower() in {".db", ".sqlite", ".sqlite3"}
    )
]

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
