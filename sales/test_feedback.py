from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from .models import Feedback
from .roles import ADMIN, configure_role_groups


class PublicFeedbackTests(TestCase):
    def test_visitor_submits_feedback_without_an_account(self):
        browser = Client(enforce_csrf_checks=True)
        url = reverse("feedback")
        response = browser.get(url)
        self.assertContains(response, "Обратная связь")
        data = {
            "csrfmiddlewaretoken": browser.cookies["csrftoken"].value,
            "name": "Учебный посетитель",
            "message": "Подскажите, где посмотреть меню.",
        }
        response = browser.post(url, data)
        self.assertRedirects(response, reverse("feedback_received"))
        record = Feedback.objects.get()
        self.assertEqual(record.name, data["name"])
        self.assertEqual(record.message, data["message"])
        self.assertNotContains(browser.get(reverse("feedback_received")), record.name)

    def test_invalid_feedback_is_not_saved(self):
        response = self.client.post(
            reverse("feedback"), {"name": "", "message": "", "email": "invalid"}
        )
        self.assertEqual(set(response.context["form"].errors), {"name", "email", "message"})
        self.assertFalse(Feedback.objects.exists())


class FeedbackAdministrationTests(TestCase):
    def test_administrator_can_filter_and_resolve_feedback_without_editing_message(self):
        profile = get_user_model().objects.create_user(username="feedback-admin", is_staff=True)
        profile.groups.add(configure_role_groups()[ADMIN])
        self.client.force_login(profile)
        feedback = Feedback.objects.create(name="Учебный автор", message="Сообщение")
        listing = reverse("admin:sales_feedback_changelist")
        self.assertContains(self.client.get(listing, {"status__exact": "new"}), "Учебный автор")
        response = self.client.post(
            reverse("admin:sales_feedback_change", args=[feedback.pk]),
            {"status": Feedback.Status.RESOLVED, "message": "Удалённый текст", "_save": "1"},
        )
        self.assertRedirects(response, listing)
        feedback.refresh_from_db()
        self.assertEqual(feedback.status, Feedback.Status.RESOLVED)
        self.assertEqual(feedback.message, "Сообщение")
        self.assertNotContains(self.client.get(listing, {"status__exact": "new"}), "Учебный автор")
