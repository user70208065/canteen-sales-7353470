from tempfile import TemporaryDirectory

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from .documents import MAX_FILE_SIZE
from .models import Document
from .roles import ADMIN, CASHIER, MANAGER, configure_role_groups


class DocumentUploadTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        groups = configure_role_groups()
        users = get_user_model().objects
        cls.manager = users.create_user(username="document-manager")
        cls.manager.groups.add(groups[MANAGER])
        cls.cashier = users.create_user(username="document-cashier")
        cls.cashier.groups.add(groups[CASHIER])
        cls.other = users.create_user(username="other-manager")
        cls.other.groups.add(groups[MANAGER])
        cls.administrator = users.create_user(username="document-admin")
        cls.administrator.groups.add(groups[ADMIN])

    def test_manager_uploads_a_file_with_metadata(self):
        self.client.force_login(self.manager)
        url = reverse("document_upload")
        contents = "Учебная ведомость".encode()
        with TemporaryDirectory(dir=settings.BASE_DIR) as media:
            with self.settings(MEDIA_ROOT=media):
                response = self.client.post(
                    url, {"title": "Ведомость", "file": SimpleUploadedFile("source.txt", contents)}
                )
                self.assertRedirects(response, url)
                document = Document.objects.get()
                self.assertEqual(document.owner, self.manager)
                self.assertEqual(document.original_name, "source.txt")
                self.assertEqual(document.size_bytes, len(contents))
                with document.file.open("rb") as file:
                    self.assertEqual(file.read(), contents)

    def test_rejects_disallowed_or_oversized_files(self):
        self.client.force_login(self.manager)
        for name, data in (("image.html", b"demo"), ("wrong.pdf", b"demo"),
                           ("large.txt", b"a" * (MAX_FILE_SIZE + 1))):
            with self.subTest(name=name):
                response = self.client.post(
                    reverse("document_upload"),
                    {"title": "Ведомость", "file": SimpleUploadedFile(name, data)},
                )
                self.assertIn("file", response.context["form"].errors)
        self.assertFalse(Document.objects.exists())

    def test_cashier_cannot_upload_documents(self):
        self.client.force_login(self.cashier)
        self.assertEqual(self.client.get(reverse("document_upload")).status_code, 403)

    def test_download_checks_owner_and_privileged_role(self):
        with TemporaryDirectory(dir=settings.BASE_DIR) as media:
            with self.settings(MEDIA_ROOT=media):
                self.client.force_login(self.manager)
                self.client.post(
                    reverse("document_upload"),
                    {"title": "Учебный файл", "file": SimpleUploadedFile("sample.txt", b"trial")},
                )
                document = Document.objects.get()
                path = reverse("document_download", args=[document.pk])
                self.assertContains(self.client.get(reverse("document_upload")), path)
                for account in (self.manager, self.administrator):
                    self.client.force_login(account)
                    response = self.client.get(path)
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(response["Content-Disposition"], 'attachment; filename="sample.txt"')
                    self.assertEqual(b"".join(response.streaming_content), b"trial")
                    response.close()
                self.client.force_login(self.other)
                self.assertEqual(self.client.get(path).status_code, 404)
                self.client.force_login(self.cashier)
                self.assertEqual(self.client.get(path).status_code, 403)
