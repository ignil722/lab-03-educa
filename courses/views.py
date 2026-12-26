import json

# Пакет django-braces предоставляет метод render_json_response для ответа сортировки.
from braces.views import JsonRequestResponseMixin
from django.apps import apps
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.db import transaction
from django.forms import modelform_factory
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views import View
from django.views.generic import CreateView, DeleteView, ListView, UpdateView

from .cache import invalidate
from .forms import ModuleFormSet
from .models import CONTENT_TYPES, Content, Course, Module

MANAGE = reverse_lazy("manage_course_list")
CONTENT_LABELS = {"text": "Текст", "file": "Файл", "image": "Изображение", "video": "Видео"}


# Ограничивает QuerySet объектами текущего преподавателя. super() получает базовый запрос представления.
class OwnerMixin:
    def get_queryset(self):
        return super().get_queryset().filter(owner=self.request.user)


# Перед сохранением проверенной формы назначает текущего преподавателя владельцем объекта.
class OwnerEditMixin:
    def form_valid(self, form):
        form.instance.owner = self.request.user
        return super().form_valid(form)


# LoginRequiredMixin проверяет вход, PermissionRequiredMixin проверяет разрешение Django.
class ManageCourseMixin(LoginRequiredMixin, PermissionRequiredMixin):
    model = Course
    fields = ("subject", "title", "slug", "overview")
    success_url = MANAGE


# ListView получает список курсов из QuerySet и передаёт его шаблону.
class ManageCourseListView(ManageCourseMixin, OwnerMixin, ListView):
    permission_required = "courses.view_course"
    template_name = "courses/manage/list.html"


# CreateView проверяет форму и создаёт курс. Владелец назначается в OwnerEditMixin.
class CourseCreateView(ManageCourseMixin, OwnerEditMixin, CreateView):
    permission_required = "courses.add_course"
    template_name = "courses/manage/form.html"


# UpdateView загружает курс по ID и сохраняет изменения. OwnerMixin ограничивает выборку.
class CourseUpdateView(ManageCourseMixin, OwnerMixin, OwnerEditMixin, UpdateView):
    permission_required = "courses.change_course"
    template_name = "courses/manage/form.html"


# DeleteView использует ту же проверку владельца при удалении курса.
class CourseDeleteView(ManageCourseMixin, OwnerMixin, DeleteView):
    permission_required = "courses.delete_course"
    template_name = "courses/manage/delete.html"


# Выбирает модуль по ID и проверяет владельца через связанный курс.
class OwnedModuleMixin(LoginRequiredMixin, PermissionRequiredMixin):
    def owned_module(self, pk):
        return get_object_or_404(
            Module.objects.select_related("course"), pk=pk, course__owner=self.request.user,
        )


class CourseModuleUpdateView(ManageCourseMixin, View):
    permission_required = "courses.change_course"

    # Маршрут передаёт pk курса. POST заполняет набор форм, а GET показывает текущие данные.
    def dispatch_form(self, request, pk):
        course = get_object_or_404(Course, pk=pk, owner=request.user)
        formset = ModuleFormSet(request.POST if request.method == "POST" else None, instance=course)
        if request.method == "POST" and formset.is_valid():
            with transaction.atomic():
                formset.save()
            return redirect(MANAGE)
        return render(request, "courses/manage/formset.html", {"course": course, "formset": formset})

    get = post = dispatch_form


class ModuleContentListView(OwnedModuleMixin, View):
    permission_required = "courses.view_course"

    def get(self, request, pk):
        module = self.owned_module(pk)
        # Шаблону передаём модуль, курс, материалы и подписи допустимых типов.
        return render(request, "courses/manage/contents.html", {
            "module": module, "course": module.course,
            "contents": module.contents.prefetch_related("item"),
            "types": CONTENT_LABELS.items(),
        })


class ContentCreateUpdateView(OwnedModuleMixin, View):
    def get_permission_required(self):
        action = "change" if "pk" in self.kwargs else "add"
        return ("courses.change_course", f"courses.{action}_content")

    def handle_form(self, request, module_id, kind, pk=None):
        module = self.owned_module(module_id)
        if kind not in CONTENT_TYPES:
            raise Http404
        # Получаем класс модели по уже проверенному типу материала из URL.
        model = apps.get_model("courses", kind)
        item = None
        if pk is not None:
            link = get_object_or_404(Content, pk=pk, module=module, content_type__app_label="courses",
                                     content_type__model=kind)
            item = get_object_or_404(model, pk=link.object_id, owner=request.user)
        field = {"text": "content", "video": "url"}.get(kind, "file")
        # Django строит форму с заголовком и полем, характерным для выбранного типа.
        form_class = modelform_factory(model, fields=("title", field))
        # Текстовые значения поступают через request.POST, загруженные файлы — через request.FILES.
        form = form_class(request.POST if request.method == "POST" else None,
                          request.FILES if request.method == "POST" else None, instance=item)
        if request.method == "POST" and form.is_valid():
            with transaction.atomic():
                # Получаем объект из формы, заполняем владельца и только затем сохраняем в базу.
                obj = form.save(commit=False)
                obj.owner = request.user
                obj.save()
                if item is None:
                    # Новый материал связывается с модулем через запись Content.
                    Content.objects.create(module=module, item=obj)
            return redirect("module_content_list", pk=module.pk)
        return render(request, "courses/manage/content_form.html", {
            "form": form, "module": module, "item": item, "kind": CONTENT_LABELS[kind],
        })

    get = post = handle_form


# Удаляет связь с модулем. Сам материал удаляет, когда он принадлежит пользователю и других связей нет.
class ContentDeleteView(OwnedModuleMixin, View):
    permission_required = ("courses.change_course", "courses.delete_content")

    def post(self, request, pk):
        content = get_object_or_404(Content, pk=pk, module__course__owner=request.user)
        module_id = content.module_id
        with transaction.atomic():
            item = content.item
            content.delete()
            if item is not None and item.owner_id == request.user.pk and not item.links.exists():
                item.delete()
        return redirect("module_content_list", pk=module_id)


# Общее представление проверяет права и сохраняет порядок. Подклассы задают модель и поля связи.
class OrderView(LoginRequiredMixin, PermissionRequiredMixin, JsonRequestResponseMixin, View):
    def dispatch(self, request, *args, **kwargs):
        try:
            return super().dispatch(request, *args, **kwargs)
        except (ValueError, UnicodeError):
            return self.render_json_response({"error": "Некорректный JSON."}, status=400)

    def invalid_order(self):
        return self.render_json_response({"error": "Некорректный список элементов или позиций."}, status=400)

    def post(self, request):
        # Тело POST содержит JSON со строковыми ID и числовыми позициями. Список пар сохраняет повторяющиеся ключи для проверки.
        pairs = json.loads(request.body, object_pairs_hook=lambda entries: entries)
        if not isinstance(pairs, list) or not pairs:
            return self.invalid_order()
        mapping = {}
        for pair in pairs:
            if not isinstance(pair, tuple):
                return self.invalid_order()
            key, position = pair
            if not key.isascii() or not key.isdecimal() or len(key) > 19 or type(position) is not int:
                return self.invalid_order()
            pk = int(key)
            if str(pk) != key or not 0 < pk <= 2**63 - 1 or pk in mapping:
                return self.invalid_order()
            mapping[pk] = position
        # Позиции должны образовывать непрерывную последовательность от 0 без повторений.
        if sorted(mapping.values()) != list(range(len(mapping))):
            return self.invalid_order()
        with transaction.atomic():
            owned = self.model.objects.select_for_update().filter(**{self.owner_lookup: request.user})
            items = list(owned.filter(pk__in=mapping))
            if len(items) != len(mapping):
                return self.invalid_order()
            parent = getattr(items[0], self.parent_field)
            # Проверяем, что клиент прислал все элементы одного курса или модуля.
            siblings = owned.filter(**{self.parent_field: parent})
            if set(siblings.values_list("pk", flat=True)) != mapping.keys():
                return self.invalid_order()
            for item in items:
                item.order = mapping[item.pk]
            # Обновляем позиции пакетом и вызываем обработчик после записи.
            self.model.objects.bulk_update(items, ["order"])
            self.order_saved(parent)
        return self.render_json_response({"saved": "OK"})

    def order_saved(self, parent):
        pass


# Передаёт общей сортировке модель Module и связывает элементы через course_id.
class ModuleOrderView(OrderView):
    model = Module
    permission_required = ("courses.change_course", "courses.change_module")
    owner_lookup = "course__owner"
    parent_field = "course_id"

    def order_saved(self, parent):
        # Сортировка модулей обновляет кэш каталога.
        invalidate(catalog=True)


# Передаёт общей сортировке модель Content и связывает элементы через module_id.
class ContentOrderView(OrderView):
    model = Content
    permission_required = ("courses.change_course", "courses.change_content")
    owner_lookup = "module__course__owner"
    parent_field = "module_id"

    def order_saved(self, parent):
        # После сортировки материалов удаляется кэш фрагмента этого модуля.
        invalidate(module_ids=[parent])
