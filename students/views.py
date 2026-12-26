import mimetypes
from pathlib import PurePosixPath

from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from django.urls import reverse, reverse_lazy
from django.views.generic import CreateView, DetailView, FormView, ListView

from courses.models import Content, Course, File, Image

from .forms import CourseEnrollForm


# CreateView использует встроенную UserCreationForm для создания пользователя.
class StudentRegistrationView(CreateView):
    form_class = UserCreationForm
    template_name = "students/registration.html"
    success_url = reverse_lazy("student_course_list")

    def form_valid(self, form):
        # Сначала базовый метод сохраняет пользователя в self.object. Затем login открывает ему сеанс.
        response = super().form_valid(form)
        login(self.request, self.object)
        return response


# FormView проверяет форму записи. LoginRequiredMixin требует вход, а запись принимается через POST.
class StudentEnrollCourseView(LoginRequiredMixin, FormView):
    form_class = CourseEnrollForm
    template_name = "students/enroll.html"
    http_method_names = ["post", "options"]

    def form_valid(self, form):
        self.course = form.cleaned_data["course"]
        # В связующую таблицу курса добавляется пользователь из текущего запроса.
        self.course.students.add(self.request.user)
        return super().form_valid(form)

    def form_invalid(self, form):
        return self.render_to_response(self.get_context_data(form=form), status=400)

    def get_success_url(self):
        # Переход после записи строится из имени маршрута и ID курса.
        return reverse("student_course_detail", args=[self.course.pk])


# Общий QuerySet личного кабинета содержит только курсы, на которые записан пользователь.
class StudentCourseMixin(LoginRequiredMixin):
    def get_queryset(self):
        return Course.objects.filter(students=self.request.user)


# ListView передаёт студенту список доступных ему курсов.
class StudentCourseListView(StudentCourseMixin, ListView):
    template_name = "students/list.html"


# DetailView выбирает курс из разрешённой выборки и передаёт его шаблону.
class StudentCourseDetailView(StudentCourseMixin, DetailView):
    template_name = "students/detail.html"

    def get_context_data(self, **kwargs):
        modules = list(self.object.modules.all())
        # ID модуля берётся из URL. При его отсутствии выбирается первый модуль курса.
        selected = self.kwargs.get("module_id")
        module = next((entry for entry in modules if entry.pk == selected), None) if selected else next(iter(modules), None)
        # Если выбранный модуль не принадлежит курсу, Django возвращает 404.
        if selected and module is None:
            raise Http404
        return super().get_context_data(modules=modules, module=module, **kwargs)


# FileResponse передаёт файл потоком. attachment определяет скачивание или показ в браузере.
def material_response(item, attachment):
    if not item or not item.file:
        raise Http404
    try:
        stream = item.file.open("rb")
    except FileNotFoundError as error:
        raise Http404 from error
    name = PurePosixPath(item.file.name).name
    media_type = "application/octet-stream" if attachment else mimetypes.guess_type(name)[0]
    response = FileResponse(stream, as_attachment=attachment, filename=name, content_type=media_type)
    # Ответ содержит запрет на сохранение копии файла в кэше.
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    return response


@login_required
# Изображение или файл доступен по ID материала только записанному на курс пользователю.
def course_material(request, pk):
    content = get_object_or_404(Content.objects.filter(
        module__course__students=request.user, content_type__app_label="courses",
        content_type__model__in=("image", "file"),
    ), pk=pk)
    return material_response(content.item, attachment=content.content_type.model == "file")


@login_required
# Для загрузок преподавателя проверяем владельца файла. Суперпользователь может открыть любой из них.
def staff_media(request, name):
    for model in (File, Image):
        queryset = model.objects.filter(file=name)
        if not request.user.is_superuser:
            queryset = queryset.filter(owner=request.user)
        item = queryset.first()
        if item:
            return material_response(item, attachment=model is File)
    raise Http404
