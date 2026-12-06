from django.test import Client, TestCase
from django.urls import reverse

from .models import Feedback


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
