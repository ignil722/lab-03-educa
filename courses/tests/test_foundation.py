from secrets import token_urlsafe

from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from courses.models import Content, Course, Module, Subject, Text

TEST_PASSWORD = token_urlsafe(24)
TEST_STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
TEST_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]


@override_settings(
    STORAGES=TEST_STORAGES, PASSWORD_HASHERS=TEST_HASHERS, EDUCA_DEMO_PASSWORD=TEST_PASSWORD,
)
class FoundationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)
        cls.course = Course.objects.get(slug="educa")

    def test_order_is_allocated_per_parent_and_survives_save(self):
        self.assertEqual(list(self.course.modules.values_list("order", flat=True)), [0, 1])
        module = self.course.modules.first()
        module.title = "Новое название"
        module.save()
        self.assertEqual(module.order, 0)
        self.assertEqual(Module.objects.create(course=self.course, title="Третий").order, 2)
        self.assertEqual(Course.objects.get(slug="second-teacher").modules.first().order, 0)
        self.assertEqual(list(module.contents.values_list("order", flat=True)), [0, 1, 2, 3])

    def test_polymorphic_links_resolve_to_four_models(self):
        contents = self.course.modules.first().contents.all()
        self.assertEqual([link.item._meta.model_name for link in contents], ["text", "image", "file", "video"])

    def test_fixture_restores_subject_and_seed_is_repeatable(self):
        Subject.objects.get(slug="protocols").delete()
        call_command("loaddata", "subjects", verbosity=0)
        self.assertTrue(Subject.objects.filter(slug="protocols").exists())
        call_command("seed_demo", verbosity=0)
        call_command("seed_demo", verbosity=0)
        self.assertEqual((Subject.objects.count(), Course.objects.count(), Module.objects.count(),
                          Content.objects.count()), (3, 4, 7, 9))

    def test_login_validates_password_and_logout_requires_post(self):
        login_url, logout_url = reverse("login"), reverse("logout")
        self.assertEqual(self.client.post(login_url, {"username": "teacher", "password": "wrong"}).status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)
        response = self.client.post(login_url, {"username": "teacher", "password": TEST_PASSWORD, "next": "/admin/"})
        self.assertRedirects(response, "/admin/", fetch_redirect_response=False)
        self.assertEqual(self.client.get(logout_url).status_code, 405)
        self.assertContains(self.client.post(logout_url), "Вы вышли из системы")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_deleting_item_cascades_to_generic_link(self):
        item = Text.objects.get(title="Конспект занятия")
        link = item.links.get()
        item.delete()
        self.assertFalse(Content.objects.filter(pk=link.pk).exists())
