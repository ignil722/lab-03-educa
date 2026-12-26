import json
from io import BytesIO

from PIL import Image as Canvas

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from courses.models import Course, Module
from .test_foundation import TEST_HASHERS, TEST_PASSWORD, TEST_STORAGES


@override_settings(
    STORAGES=TEST_STORAGES, PASSWORD_HASHERS=TEST_HASHERS, EDUCA_DEMO_PASSWORD=TEST_PASSWORD,
)
class ManagementTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)
        User = get_user_model()
        cls.teacher = User.objects.get(username="teacher")
        cls.student = User.objects.get(username="student")
        cls.course = Course.objects.get(slug="educa")
        cls.other = Course.objects.get(slug="second-teacher")
        cls.first, cls.second = cls.course.modules.all()

    def setUp(self):
        self.client.force_login(self.teacher)

    def test_teacher_list_only_includes_owned_courses(self):
        response = self.client.get(reverse("manage_course_list"))
        self.assertEqual(len(response.context["object_list"]), 3)
        self.assertNotContains(response, self.other.title)

    def test_anonymous_redirect_and_student_forbidden(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse("manage_course_list")).status_code, 302)
        self.client.force_login(self.student)
        self.assertEqual(self.client.get(reverse("manage_course_list")).status_code, 403)

    def test_course_creation_sets_owner_even_if_another_id_is_posted(self):
        response = self.client.post(reverse("course_create"), {
            "subject": self.course.subject_id, "title": "Новый", "slug": "new-demo",
            "overview": "Описание", "owner": self.other.owner_id,
        })
        self.assertRedirects(response, reverse("manage_course_list"))
        self.assertEqual(Course.objects.get(slug="new-demo").owner, self.teacher)

    def test_course_update_and_delete(self):
        data = {"subject": self.course.subject_id, "title": "Изменённый", "slug": "educa", "overview": "Описание"}
        self.assertEqual(self.client.post(reverse("course_edit", args=[self.course.pk]), data).status_code, 302)
        self.course.refresh_from_db()
        self.assertEqual(self.course.title, "Изменённый")
        url = reverse("course_delete", args=[self.course.pk])
        self.assertContains(self.client.get(url), self.course.title)
        self.assertTrue(Course.objects.filter(pk=self.course.pk).exists())
        self.assertEqual(self.client.post(url).status_code, 302)
        self.assertFalse(Course.objects.filter(pk=self.course.pk).exists())

    def test_foreign_course_and_module_return_not_found(self):
        for name in ("course_edit", "course_delete", "course_module_update"):
            self.assertEqual(self.client.get(reverse(name, args=[self.other.pk])).status_code, 404)
        url = reverse("module_content_list", args=[self.other.modules.first().pk])
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_formset_can_add_edit_and_delete_modules(self):
        response = self.client.post(reverse("course_module_update", args=[self.course.pk]), {
            "modules-TOTAL_FORMS": 3, "modules-INITIAL_FORMS": 2,
            "modules-0-id": self.first.pk, "modules-0-title": "Изменён",
            "modules-1-id": self.second.pk, "modules-1-DELETE": "on",
            "modules-2-title": "Добавлен",
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(list(self.course.modules.values_list("title", flat=True)), ["Изменён", "Добавлен"])
        self.assertFalse(Module.objects.filter(pk=self.second.pk).exists())

    def test_invalid_formset_does_not_change_modules(self):
        response = self.client.post(reverse("course_module_update", args=[self.course.pk]), {"modules-TOTAL_FORMS": 1})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["formset"].non_form_errors())
        self.assertEqual(self.course.modules.count(), 2)

    def test_four_content_forms_accept_required_payloads(self):
        image = BytesIO()
        Canvas.new("RGB", (8, 8)).save(image, "PNG")
        kinds = [
            ("text", {"content": "Текст"}),
            ("file", {"file": SimpleUploadedFile("notes.txt", b"hello")}),
            ("image", {"file": SimpleUploadedFile("figure.png", image.getvalue(), "image/png")}),
            ("video", {"url": "https://vimeo.com/123456"}),
        ]
        for kind, data in kinds:
            with self.subTest(kind=kind):
                response = self.client.post(reverse("module_content_create", args=[self.second.pk, kind]),
                                            {"title": kind, **data})
                self.assertEqual(response.status_code, 302)
                items = [link.item for link in self.second.contents.filter(content_type__model=kind)]
                self.assertIn((kind, self.teacher), [(item.title, item.owner) for item in items])

    def test_material_edit_requires_matching_kind_and_module(self):
        link = self.first.contents.get(content_type__model="text")
        for module, kind in ((self.second, "text"), (self.first, "video")):
            url = reverse("module_content_update", args=[module.pk, kind, link.pk])
            self.assertEqual(self.client.get(url).status_code, 404)
        url = reverse("module_content_update", args=[self.first.pk, "text", link.pk])
        self.assertEqual(self.client.post(url, {"title": "Изменён", "content": "Новый текст"}).status_code, 302)
        self.assertEqual(self.first.contents.get(pk=link.pk).item.content, "Новый текст")

    def test_material_delete_requires_post_and_owns_target(self):
        link = self.first.contents.first()
        url = reverse("module_content_delete", args=[link.pk])
        self.assertEqual(self.client.get(url).status_code, 405)
        foreign = self.other.modules.first().contents.first()
        self.assertEqual(self.client.post(reverse("module_content_delete", args=[foreign.pk])).status_code, 404)
        self.assertEqual(self.client.post(url).status_code, 302)
        self.assertFalse(self.first.contents.filter(pk=link.pk).exists())

    def test_full_module_order_is_saved(self):
        response = self.client.post(reverse("module_order"), {self.second.pk: 0, self.first.pk: 1}, content_type="application/json")
        self.assertEqual(response.json(), {"saved": "OK"})
        self.assertEqual(list(self.course.modules.values_list("pk", flat=True)), [self.second.pk, self.first.pk])

    def test_full_content_order_is_saved(self):
        original = list(self.first.contents.values_list("pk", flat=True))
        positions = {pk: index for index, pk in enumerate(reversed(original))}
        response = self.client.post(reverse("content_order"), positions, content_type="application/json")
        self.assertEqual(response.json(), {"saved": "OK"})
        self.assertEqual(list(self.first.contents.values_list("pk", flat=True)), original[::-1])

    def test_invalid_order_foreign_items_and_missing_csrf_are_rejected(self):
        url = reverse("module_order")
        foreign = self.other.modules.first()
        invalid_mappings = [
            {self.first.pk: 0}, {self.first.pk: 0, foreign.pk: 1},
            {self.first.pk: False, self.second.pk: 1}, {self.first.pk: 0, self.second.pk: 0},
        ]
        for payload in ['{', '[]', *map(json.dumps, invalid_mappings)]:
            with self.subTest(payload=payload):
                self.assertEqual(self.client.post(url, payload, content_type="application/json").status_code, 400)
        strict_client = Client(enforce_csrf_checks=True)
        strict_client.force_login(self.teacher)
        response = strict_client.post(url, {self.first.pk: 1, self.second.pk: 0}, content_type="application/json")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(list(self.course.modules.values_list("pk", flat=True)), [self.first.pk, self.second.pk])
