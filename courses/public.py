from uuid import uuid4

from django.core.cache import cache
from django.db.models import Count
from django.http import Http404
from django.views.generic import DetailView, ListView

from students.forms import CourseEnrollForm

from .cache import CACHE_SECONDS, CATALOG_GENERATION
from .models import Course, Subject


# ListView готовит список курсов для публичного шаблона. Выборку определяет get_queryset.
class CourseListView(ListView):
    template_name = "courses/public/list.html"

    def get_queryset(self):
        # Версия каталога входит в ключ. При её удалении старые записи перестают использоваться.
        generation = cache.get_or_set(CATALOG_GENERATION, lambda: uuid4().hex, timeout=None)
        slug = self.kwargs.get("slug")
        key = f"courses:catalog:{generation}:{slug or '*'}"
        payload = cache.get(key)
        # При промахе читаем данные из ORM. Пустой список курсов тоже кэшируется.
        if payload is None:
            subjects = list(Subject.objects.annotate(course_count=Count("courses")).order_by("pk"))
            subject = next((entry for entry in subjects if entry.slug == slug), None)
            if slug and subject is None:
                raise Http404
            courses = Course.objects.select_related("subject", "owner").annotate(
                module_count=Count("modules"),
            ).order_by("pk")
            if subject:
                courses = courses.filter(subject=subject)
            # Преобразуем QuerySet в список перед кэшированием, чтобы сохранить результаты запроса.
            payload = (subjects, subject, list(courses))
            cache.set(key, payload, CACHE_SECONDS)
        self.subjects, self.subject, courses = payload
        return courses

    # Добавляем в контекст дисциплины и активный фильтр.
    def get_context_data(self, **kwargs):
        return super().get_context_data(subjects=self.subjects, subject=self.subject, **kwargs)


# DetailView находит курс по slug. Шаблон получает курс, дисциплину и список модулей.
class CourseDetailView(DetailView):
    model = Course
    template_name = "courses/public/detail.html"
    queryset = Course.objects.select_related("subject", "owner").prefetch_related("modules")

    def get_context_data(self, **kwargs):
        student = self.request.user
        # Статус записи проверяется для текущего пользователя, чтобы показать правильное действие.
        enrolled = student.is_authenticated and self.object.students.filter(pk=student.pk).exists()
        # Передаём ID курса в скрытое поле будущей формы POST.
        form = CourseEnrollForm(initial={"course": self.object.pk})
        return super().get_context_data(enrolled=enrolled, enroll_form=form, **kwargs)
