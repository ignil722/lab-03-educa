from django.contrib import admin

from .models import Content, Course, File, Image, Module, Subject, Text, Video


# Декоратор связывает модель дисциплины с настройками её страницы в Django admin.
@admin.register(Subject)
class SubjectAdmin(admin.ModelAdmin):
    list_display = ("title", "slug")
    prepopulated_fields = {"slug": ("title",)}


# StackedInline добавляет формы модулей на страницу редактирования курса.
class ModuleInline(admin.StackedInline):
    model = Module
    extra = 0


# CourseAdmin настраивает столбцы, фильтры, поиск и формы модулей в админке.
@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ("title", "subject", "owner", "created")
    list_filter = ("created", "subject")
    search_fields = ("title", "overview")
    prepopulated_fields = {"slug": ("title",)}
    inlines = (ModuleInline,)


admin.site.register((Module, Content, Text, File, Image, Video))
