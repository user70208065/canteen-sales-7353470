from django.test import SimpleTestCase
from django.urls import reverse


class HomePageTests(SimpleTestCase):
    def test_home_page_shows_demo_menu(self):
        response = self.client.get(reverse("home"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "sales/home.html")
        self.assertContains(response, "Учёт продаж столовой")
        self.assertContains(response, "Гречка с куриной котлетой")
        self.assertContains(response, "175&nbsp;₽")
