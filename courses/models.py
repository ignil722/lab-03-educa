from django.conf import settings
# ContentTypes позволяет одной модели ссылаться на объекты разных моделей.
from django.contrib.contenttypes.fields import GenericForeignKey, GenericRelation
from django.contrib.contenttypes.models import ContentType
from urllib.parse import urlparse

from django.db import models
from django.template.loader import render_to_string

from .fields import OrderField
from .validators import validate_course_slug

CONTENT_TYPES = ("text", "file", "image", "video")


# Модель дисциплины наследует операции ORM от models.Model.
class Subject(models.Model):
    title = models.CharField("Название", max_length=200)
    slug = models.SlugField(max_length=200, unique=True)

    class Meta:
        ordering = ["title"]
        verbose_name = "дисциплина"
        verbose_name_plural = "дисциплины"

    def __str__(self):
        return self.title


# Курс хранит ссылки на владельца и дисциплину.
class Course(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="Владелец",
                              on_delete=models.CASCADE, related_name="courses_created")
    subject = models.ForeignKey(Subject, verbose_name="Дисциплина",
                                on_delete=models.CASCADE, related_name="courses")
    title = models.CharField("Название", max_length=200)
    slug = models.SlugField(max_length=200, unique=True, validators=[validate_course_slug])
    overview = models.TextField("Описание")
    created = models.DateTimeField("Создан", auto_now_add=True)
    # Связь многие ко многим хранит записи студентов на курсы в связующей таблице.
    students = models.ManyToManyField(settings.AUTH_USER_MODEL, related_name="courses_joined", blank=True)

    class Meta:
        ordering = ["-created", "pk"]
        verbose_name = "курс"
        verbose_name_plural = "курсы"

    def __str__(self):
        return self.title


# Модуль относится к одному курсу. Поле order задаёт его позицию внутри этого курса.
class Module(models.Model):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="modules")
    title = models.CharField("Название", max_length=200)
    description = models.TextField("Описание", blank=True)
    order = OrderField("Порядок", blank=True, for_fields=["course"])

    class Meta:
        ordering = ["order", "pk"]
        verbose_name = "модуль"
        verbose_name_plural = "модули"

    def __str__(self):
        return self.title


# Эта запись связывает модуль с конкретным учебным материалом.
class Content(models.Model):
    module = models.ForeignKey(Module, on_delete=models.CASCADE, related_name="contents")
    content_type = models.ForeignKey(
        ContentType, on_delete=models.CASCADE,
        limit_choices_to={"app_label": "courses", "model__in": CONTENT_TYPES},
    )
    object_id = models.PositiveIntegerField()
    # Django определяет модель по content_type и находит запись по object_id.
    item = GenericForeignKey()
    order = OrderField("Порядок", blank=True, for_fields=["module"])

    class Meta:
        ordering = ["order", "pk"]
        indexes = [models.Index(fields=["content_type", "object_id"])]
        verbose_name = "материал модуля"
        verbose_name_plural = "материалы модулей"

    def __str__(self):
        return str(self.item or self.module)


# Абстрактный родитель задаёт общие поля для всех видов материалов.
class ItemBase(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                              related_name="%(class)s_related")
    title = models.CharField("Название", max_length=200)
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)
    # Обратная связь позволяет найти записи Content, которые указывают на этот материал.
    links = GenericRelation(Content)

    class Meta:
        # Django добавляет поля родителя в таблицы дочерних моделей. Отдельную таблицу для ItemBase не создаёт.
        abstract = True

    def __str__(self):
        return self.title


    # Выбираем шаблон по имени модели и передаём материал вместе с его записью Content.
    def render(self, content=None):
        host = urlparse(self.url).hostname if hasattr(self, "url") else None
        return render_to_string(f"courses/content/{self._meta.model_name}.html", {
            "item": self, "content": content,
            "embeddable": host in {"youtube.com", "www.youtube.com", "youtu.be", "vimeo.com", "www.vimeo.com"},
        })


# Текст наследует владельца, название и даты. Поле content содержит сам текст.
class Text(ItemBase):
    content = models.TextField("Текст")

    class Meta:
        verbose_name_plural = "тексты"


# FileField хранит имя загруженного файла относительно хранилища.
class File(ItemBase):
    file = models.FileField("Файл", upload_to="files/")

    class Meta:
        verbose_name_plural = "файлы"


# ImageField хранит имя изображения и проверяет его формат при проверке формы.
class Image(ItemBase):
    file = models.ImageField("Изображение", upload_to="images/")

    class Meta:
        verbose_name_plural = "изображения"


# Для видео сохраняется URL источника.
class Video(ItemBase):
    url = models.URLField("Ссылка на видео")

    class Meta:
        verbose_name_plural = "видео"
