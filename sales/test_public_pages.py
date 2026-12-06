from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import CanteenSettings, Category, Product, StockBalance
from .roles import ADMIN, configure_role_groups


class ProductPageTests(TestCase):
    def test_guest_sees_product_price_category_and_actual_availability(self):
        category = Category.objects.create(name="Супы")
        product = Product.objects.create(category=category, name="Борщ", price=Decimal("95.50"))
        path = reverse("menu_product", args=[product.pk])
        self.assertContains(self.client.get(reverse("home")), path)
        page = self.client.get(path)
        self.assertContains(page, "Борщ")
        self.assertContains(page, "95,50&nbsp;₽")
        self.assertContains(page, reverse("menu_category", args=[category.pk]))
        self.assertContains(page, "Временно отсутствует")
        StockBalance.objects.create(product=product, quantity=5)
        self.assertContains(self.client.get(path), "В наличии")

        product.is_active = False
        product.save(update_fields=["is_active"])
        self.assertEqual(self.client.get(path).status_code, 404)


class PublicInformationTests(TestCase):
    def test_about_page_is_public_and_links_to_menu_and_feedback(self):
        response = self.client.get(reverse("about"))
        self.assertContains(response, "учёта реализации продуктов питания")
        self.assertContains(response, f'href="{reverse("home")}"')
        self.assertContains(response, f'href="{reverse("feedback")}"')

    def test_opening_hours_use_settings_and_have_an_empty_state(self):
        path = reverse("working_hours")
        self.assertContains(self.client.get(path), "График пока не опубликован.")
        CanteenSettings.objects.create(working_hours="По будням с 09:00 до 16:00")
        self.assertContains(self.client.get(path), "По будням с 09:00 до 16:00")
        self.assertNotContains(self.client.get(path), "График пока не опубликован.")

    def test_public_help_explains_sale_price_and_links_to_public_menu_and_sign_in(self):
        response = self.client.get(reverse("help"))
        self.assertContains(response, "сумму ранее оформленного чека")
        self.assertContains(response, f'href="{reverse("menu_categories")}"')
        self.assertContains(response, f'href="{reverse("login")}"')

    def test_contacts_show_configured_address_and_work_without_it(self):
        path = reverse("contacts")
        response = self.client.get(path)
        self.assertNotContains(response, "mailto:")
        self.assertContains(response, "оставьте обращение")
        CanteenSettings.objects.create(contact_email="canteen@example.com")
        response = self.client.get(path)
        self.assertContains(response, 'href="mailto:canteen@example.com"')
        self.assertContains(response, f'href="{reverse("feedback")}"')

    def test_faq_answers_visitor_questions_and_links_to_feedback(self):
        page = self.client.get(reverse("faq"))
        self.assertContains(page, "действовавшая при продаже")
        self.assertContains(page, "<details>", count=4)
        self.assertContains(page, f'href="{reverse("feedback")}"')
        self.assertContains(self.client.get(reverse("about")), f'href="{reverse("faq")}"')

    def test_public_navigation_links_to_ten_reachable_pages(self):
        routes = (
            "home", "menu_categories", "menu_available", "about", "working_hours",
            "contacts", "help", "faq", "feedback", "login",
        )
        page = self.client.get(reverse("home"))
        public_nav = page.content.decode().split('aria-label="Разделы для посетителей">', 1)[1]
        public_nav = public_nav.split("</nav>", 1)[0]
        self.assertEqual(public_nav.count("href="), len(routes))
        for route in routes:
            with self.subTest(route=route):
                path = reverse(route)
                self.assertIn(f'href="{path}"', public_nav)
                self.assertEqual(self.client.get(path).status_code, 200)

    def test_available_menu_only_lists_active_dishes_with_stock(self):
        category = Category.objects.create(name="Супы")
        available = Product.objects.create(category=category, name="Борщ", price=95)
        Product.objects.create(category=category, name="Уха", price=80)
        inactive = Product.objects.create(category=category, name="Рассольник", price=70, is_active=False)
        StockBalance.objects.create(product=available, quantity=1)
        StockBalance.objects.create(product=inactive, quantity=10)
        response = self.client.get(reverse("menu_available"))
        self.assertContains(response, "Борщ")
        self.assertNotContains(response, "Уха")
        self.assertNotContains(response, "Рассольник")

    def test_breadcrumbs_identify_product_profile_and_administration_location(self):
        category = Category.objects.create(name="Напитки")
        product = Product.objects.create(category=category, name="Морс", price=50)
        page = self.client.get(reverse("menu_product", args=[product.pk]))
        self.assertContains(page, 'aria-label="Путь к странице"')
        self.assertContains(page, '<span aria-current="page">Морс</span>', html=True)
        path = reverse("menu_category", args=[category.pk])
        self.assertContains(page, f'<a href="{path}">Напитки</a>', html=True)

        account = get_user_model().objects.create_user(username="crumb-admin", is_staff=True)
        account.groups.add(configure_role_groups()[ADMIN])
        self.client.force_login(account)
        profile = self.client.get(reverse("account_profile"))
        self.assertContains(profile, '<span aria-current="page">Профиль</span>', html=True)
        self.assertContains(profile, reverse("account_home"))
        admin_page = self.client.get(reverse("admin:sales_category_changelist"))
        self.assertContains(admin_page, 'class="breadcrumbs"')
