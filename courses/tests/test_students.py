from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from courses.models import Course, Subject, Text
from .test_foundation import TEST_HASHERS, TEST_PASSWORD, TEST_STORAGES


@override_settings(
    STORAGES=TEST_STORAGES, PASSWORD_HASHERS=TEST_HASHERS, EDUCA_DEMO_PASSWORD=TEST_PASSWORD,
)
class StudentTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)
        cls.student = get_user_model().objects.get(username="student")
        cls.course = Course.objects.get(slug="educa")
        cls.other = Course.objects.get(slug="second-teacher")
        cls.module = cls.course.modules.first()

    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)

    def test_public_catalog_and_subject_filter(self):
        response = self.client.get(reverse("course_list"))
        self.assertContains(response, self.course.title)
        self.assertContains(response, self.other.title)
        response = self.client.get(reverse("course_list_subject", args=["protocols"]))
        self.assertContains(response, self.course.title)
        self.assertNotContains(response, self.other.title)
        self.assertEqual(self.client.get(reverse("course_list_subject", args=["unknown"])).status_code, 404)
        self.assertEqual(self.client.get(reverse("course_detail", args=["unknown"])).status_code, 404)

    def test_registration_logs_in_without_teacher_permissions(self):
        response = self.client.post(reverse("student_register"), {
            "username": "student_ui", "password1": TEST_PASSWORD, "password2": TEST_PASSWORD,
        })
        self.assertRedirects(response, reverse("student_course_list"))
        student = get_user_model().objects.get(username="student_ui")
        self.assertEqual(self.client.session["_auth_user_id"], str(student.pk))
        self.assertFalse(student.groups.exists())

    def test_enrollment_is_post_only_idempotent_and_validated(self):
        url = reverse("student_enroll_course")
        self.assertEqual(self.client.post(url, {"course": self.course.pk}).status_code, 302)
        self.assertFalse(self.course.students.exists())
        self.client.force_login(self.student)
        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertEqual(self.client.post(url, {"course": 987654}).status_code, 400)
        target = reverse("student_course_detail", args=[self.course.pk])
        for _ in range(2):
            self.assertRedirects(self.client.post(url, {"course": self.course.pk}), target)
        self.assertEqual(self.course.students.count(), 1)

    def test_unenrolled_courses_foreign_modules_and_media_are_protected(self):
        self.client.force_login(self.student)
        course_url = reverse("student_course_detail", args=[self.course.pk])
        media = self.module.contents.get(content_type__model="image")
        self.assertEqual(self.client.get(course_url).status_code, 404)
        self.assertEqual(self.client.get(reverse("student_material", args=[media.pk])).status_code, 404)
        self.course.students.add(self.student)
        self.assertEqual(self.client.get(course_url).status_code, 200)
        url = reverse("student_course_detail_module", args=[self.course.pk, self.other.modules.first().pk])
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_four_renderers_escape_text_and_serve_protected_media(self):
        self.client.force_login(self.student)
        self.course.students.add(self.student)
        text = Text.objects.get(title="Конспект занятия")
        text.content = "<b>Без разметки</b>"
        text.save()
        response = self.client.get(reverse("student_course_detail", args=[self.course.pk]))
        self.assertContains(response, "&lt;b&gt;Без разметки&lt;/b&gt;")
        self.assertContains(response, "<img ")
        self.assertContains(response, "Скачать файл")
        self.assertContains(response, "<iframe")
        self.assertContains(response, "Открыть видео на сайте источника")
        for kind in ("file", "image"):
            link = self.module.contents.get(content_type__model=kind)
            media = self.client.get(reverse("student_material", args=[link.pk]))
            self.assertEqual(media.status_code, 200)
            self.assertTrue(b"".join(media.streaming_content))
            self.assertEqual("attachment" in media["Content-Disposition"], kind == "file")

    def test_catalog_cache_avoids_queries_for_full_and_empty_catalogs(self):
        empty = Subject.objects.create(title="Пустая дисциплина", slug="empty")
        for url in (reverse("course_list"), reverse("course_list_subject", args=[empty.slug])):
            self.assertEqual(self.client.get(url).status_code, 200)
            with self.assertNumQueries(0):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_cache_invalidates_after_catalog_and_material_edits(self):
        url = reverse("course_list")
        self.assertContains(self.client.get(url), self.course.title)
        with self.captureOnCommitCallbacks(execute=True):
            self.course.title = "Обновлённый курс"
            self.course.save()
        self.assertContains(self.client.get(url), "Обновлённый курс")
        self.client.force_login(self.student)
        self.course.students.add(self.student)
        detail = reverse("student_course_detail", args=[self.course.pk])
        self.assertContains(self.client.get(detail), "Конспект занятия")
        text = Text.objects.get(title="Конспект занятия")
        with self.captureOnCommitCallbacks(execute=True):
            text.title = "Новый конспект"
            text.save()
        self.assertContains(self.client.get(detail), "Новый конспект")

    def test_empty_course_and_fragment_reorder(self):
        self.client.force_login(self.student)
        empty = Course.objects.create(subject=self.course.subject, owner=self.course.owner, title="Без модулей",
                                      slug="without-modules", overview="Демонстрация пустого курса.")
        empty.students.add(self.student)
        self.assertContains(self.client.get(reverse("student_course_detail", args=[empty.pk])),
                            "В этом курсе ещё нет учебных модулей.")
        self.course.students.add(self.student)
        detail = reverse("student_course_detail", args=[self.course.pk])
        self.client.get(detail)
        self.client.force_login(self.course.owner)
        links = list(self.module.contents.values_list("pk", flat=True))
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(reverse("content_order"),
                                        {pk: position for position, pk in enumerate(links[::-1])},
                                        content_type="application/json")
        self.assertEqual(response.status_code, 200)
        self.client.force_login(self.student)
        html = self.client.get(detail).content.decode()
        self.assertLess(html.index("Демонстрация видеоматериала"), html.index("Конспект занятия"))
