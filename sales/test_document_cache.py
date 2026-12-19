from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from time import time
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from .document_cache import DocumentCopies, LIFETIME_SECONDS
from .documents import MAX_FILE_SIZE
from .models import Document
from .roles import ADMIN, CASHIER, MANAGER, configure_role_groups


@override_settings(DOCUMENT_STORAGE_IN_DATABASE=True)
class DocumentCopyTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        groups = configure_role_groups()
        for key, role in (("owner", MANAGER), ("other", MANAGER), ("admin", ADMIN), ("cashier", CASHIER)):
            user = get_user_model().objects.create_user(username=key)
            user.groups.add(groups[role])
            setattr(cls, key, user)

    def setUp(self):
        self.work = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch("sales.document_cache.gettempdir", return_value=str(self.work)))
        self.copies = DocumentCopies()
        self.enterContext(patch("sales.documents.copies", self.copies))
        self.client.force_login(self.owner)

    def upload(self, body, name="check.txt", *, success=True):
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(reverse("document_upload"), {
                "title": "Проверка", "file": SimpleUploadedFile(name, body),
            })
        if not success:
            self.assertIn("file", response.context["form"].errors)
            return
        self.assertEqual(response.status_code, 302)
        document = Document.objects.latest("pk")
        self.assertEqual(bytes(document.content), body)
        self.assertFalse(document.file)
        return reverse("document_download", args=[document.pk])

    def download(self, url, body, source="working-copy"):
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["X-Document-Source"], source)
        self.assertEqual(response["Cache-Control"], "private, no-store")
        self.assertEqual(b"".join(response.streaming_content), body)

    def test_copy_is_private_and_name_is_generated_by_server(self):
        data = "Сверка за смену".encode()
        url = self.upload(data, "акт сверки.txt")
        path, = self.work.glob("*/*.bin")
        self.assertNotIn("акт", path.name)
        self.assertEqual(path.read_bytes(), data)
        self.assertFalse(path.is_relative_to(settings.MEDIA_ROOT))
        self.assertFalse(path.is_relative_to(settings.STATIC_ROOT))
        if os.name == "posix":
            self.assertEqual(path.parent.stat().st_mode & 0o077, 0)
            self.assertEqual(path.stat().st_mode & 0o077, 0)
        for prefix in ("/", "/static/", "/media/"):
            self.assertEqual(self.client.get(prefix + path.parent.name + "/" + path.name).status_code, 404)
        self.download(url, data)
        head = self.client.head(url)
        # Exhaust Django's test-client wrapper so it closes the file inside TestCase.
        self.assertEqual(b"".join(head.streaming_content), b"")
        self.assertEqual(head["X-Document-Source"], "working-copy")
        self.assertEqual(int(head["Content-Length"]), len(data))

    def test_pdf_and_exact_size_limit_for_text(self):
        pdf = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\n%%EOF\n"
        self.download(self.upload(pdf, "registry.pdf"), pdf)
        text = b"a" * MAX_FILE_SIZE
        self.download(self.upload(text), text)

    def test_format_size_and_empty_input_rejected_before_writes(self):
        for name, data in (
            ("test.txt", b""), ("test.txt", b"\x00"), ("encoding.txt", b"\xff"),
            ("bad.pdf", b"plain"), ("bad.html", b"demo"), ("large.txt", b"x" * (MAX_FILE_SIZE + 1)),
        ):
            with self.subTest(name=name):
                self.upload(data, name, success=False)
        self.assertFalse(Document.objects.exists())
        self.assertFalse(list(self.work.iterdir()))

    def test_denied_requests_never_recreate_a_copy(self):
        data = b"restricted"
        url = self.upload(data)
        path, = self.work.glob("*/*.bin")
        path.unlink()
        for user, expected in ((self.other, 404), (self.cashier, 403), (None, 302)):
            if user:
                self.client.force_login(user)
            else:
                self.client.logout()
            for method in (self.client.get, self.client.head):
                response = method(url)
                self.assertEqual(response.status_code, expected)
                self.assertNotIn("X-Document-Source", response)
                self.assertFalse(path.exists())
        self.client.force_login(self.admin)
        self.download(url, data)
        self.assertEqual(path.read_bytes(), data)

    def test_missing_corrupt_and_restarted_copies_are_recovered(self):
        data = b"correct"
        url = self.upload(data)
        path, = self.work.glob("*/*.bin")
        path.unlink()
        self.download(url, data)
        for corruption in (b"changed", b"correct plus", b"short"):
            path.write_bytes(corruption)
            self.download(url, data)
            self.assertEqual(path.read_bytes(), data)
        path.unlink()
        path.parent.rmdir()
        self.download(url, data)
        with patch("sales.documents.copies", DocumentCopies()):
            self.download(url, data)

    def test_disk_unavailable_falls_back_to_database_and_retries(self):
        data = b"intact"
        with patch("sales.document_cache.TemporaryDirectory", side_effect=PermissionError):
            with self.assertLogs("sales.document_cache", level="WARNING"):
                url = self.upload(data)
                self.download(url, data, "database")
        self.assertFalse(list(self.work.iterdir()))
        self.download(url, data)
        self.assertEqual(bytes(Document.objects.get().content), data)

    def test_failed_atomic_replace_removes_pending_file(self):
        with patch("sales.document_cache.os.replace", side_effect=OSError):
            with self.assertLogs("sales.document_cache", level="WARNING"):
                url = self.upload(b"intact")
                self.download(url, b"intact", "database")
        self.assertFalse(list(self.work.glob("*/*")))
        self.download(url, b"intact")

    def test_public_directory_rejected(self):
        with self.settings(STATIC_ROOT=self.work):
            with self.assertLogs("sales.document_cache", level="WARNING"):
                url = self.upload(b"private")
                self.download(url, b"private", "database")
        self.assertFalse(list(self.work.iterdir()))

    def test_age_and_count_limit(self):
        self.upload(b"first")
        first, = self.work.glob("*/*.bin")
        expired = time() - LIFETIME_SECONDS - 15
        os.utime(first, (expired, expired))
        with patch("sales.document_cache.MAX_COPIES", 2):
            self.upload(b"second")
            self.assertFalse(first.exists())
            self.upload(b"third")
            self.upload(b"fourth")
        self.assertEqual(len(list(self.work.glob("*/*.bin"))), 2)
        self.assertEqual(Document.objects.count(), 4)

    def test_concurrent_open_uses_independent_file_handles(self):
        data = b"shared" * 16384
        gate = Barrier(8)

        def read_copy(_):
            gate.wait(timeout=20)
            with self.copies.open(123, data) as stream:
                return stream.read()

        with ThreadPoolExecutor(max_workers=8) as pool:
            self.assertEqual(list(pool.map(read_copy, range(8))), [data] * 8)
        self.assertEqual(len(list(self.work.glob("*/*.bin"))), 1)
        self.assertFalse(list(self.work.glob("*/*.tmp")))

    def test_previous_files_and_missing_paths(self):
        with self.settings(MEDIA_ROOT=self.work):
            doc = Document.objects.create(
                owner=self.owner, title="Прежняя запись", original_name="old.txt", size_bytes=3,
                file=SimpleUploadedFile("old.txt", b"old"),
            )
            url = reverse("document_download", args=[doc.pk])
            self.download(url, b"old", "local-file")
            Path(doc.file.path).unlink()
            self.assertEqual(self.client.get(url).status_code, 404)
