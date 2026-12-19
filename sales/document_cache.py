"""Private, replaceable disk copies of documents whose originals are in the database."""

import logging
import os
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory, gettempdir
from threading import Lock
from time import time

from django.conf import settings


logger = logging.getLogger(__name__)
MAX_COPIES = 64
LIFETIME_SECONDS = 3600


class DocumentCopies:
    """One private directory per process. Waitress threads share the same lock."""

    def __init__(self):
        self._directory = None
        self._lock = Lock()

    def _root(self):
        if self._directory is None or not Path(self._directory.name).is_dir():
            parent = Path(gettempdir()).resolve()
            for public in (settings.BASE_DIR, settings.STATIC_ROOT, settings.MEDIA_ROOT):
                if public and parent.is_relative_to(Path(public).resolve()):
                    raise OSError("Unsafe temporary directory")
            self._directory = TemporaryDirectory(
                prefix="canteen-documents-", dir=parent, ignore_cleanup_errors=True,
            )
        root = Path(self._directory.name)
        if root.is_symlink():
            raise OSError("Unsafe temporary directory")
        return root

    @staticmethod
    def _prune(root, target):
        cutoff = time() - LIFETIME_SECONDS
        others = []
        for path in root.iterdir():
            if path.suffix == ".tmp" or path.is_symlink():
                path.unlink(missing_ok=True)
                continue
            try:
                modified = path.stat().st_mtime
            except FileNotFoundError:
                continue
            if modified <= cutoff:
                path.unlink(missing_ok=True)
            elif path != target:
                others.append((modified, path))
        # Reserve one slot for the requested document.
        for _, path in sorted(others, reverse=True)[MAX_COPIES - 1:]:
            path.unlink(missing_ok=True)

    @staticmethod
    def _verified(path, original):
        try:
            stream = path.open("rb")
        except FileNotFoundError:
            return None
        try:
            if stream.read(len(original) + 1) == original:
                stream.seek(0)
                return stream
        except OSError:
            stream.close()
            raise
        stream.close()
        return None

    @staticmethod
    def _replace(path, original):
        pending = NamedTemporaryFile(dir=path.parent, suffix=".tmp", delete=False)
        try:
            with pending:
                pending.write(original)
            os.replace(pending.name, path)
        finally:
            Path(pending.name).unlink(missing_ok=True)

    def open(self, pk, original):
        """Return a verified open file, or None so the caller can use the database."""
        with self._lock:
            try:
                root = self._root()
                path = root / f"{pk:d}.bin"
                self._prune(root, path)
                stream = self._verified(path, original)
                if stream is None:
                    path.unlink(missing_ok=True)
                    self._replace(path, original)
                    stream = self._verified(path, original)
                    if stream is None:
                        path.unlink(missing_ok=True)
                return stream
            except OSError:
                logger.warning("Рабочая копия недоступна. Используется содержимое из базы.")
                return None

    def prepare(self, pk, original):
        stream = self.open(pk, original)
        if stream is not None:
            stream.close()


copies = DocumentCopies()
