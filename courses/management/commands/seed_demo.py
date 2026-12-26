import sys
from getpass import getpass
from io import BytesIO

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from PIL import Image as Canvas, ImageDraw

from courses.models import Content, Course, File, Image, Module, Subject, Text, Video

SUBJECTS = {
    "protocols": "Протоколы и интерфейсы информационных систем",
    "security": "Информационная безопасность",
    "digital-processing": "Цифровая обработка информации",
}
COURSES = [
    ("educa", "protocols", "Разработка платформы электронного обучения",
     "Модели Django, полиморфные материалы и управление учебным контентом.",
     [("Модели и полиморфизм", "Дисциплины, курсы, модули и четыре типа материалов."),
      ("Фикстуры и аутентификация", "Загрузка дисциплин и управление сеансом.")]),
    ("security", "security", "Основы информационной безопасности",
     "Идентификация пользователей, разграничение доступа и защита данных.",
     [("Аутентификация", "Вход и проверка пароля."), ("Права доступа", "Роли и разрешения.")]),
    ("digital-processing", "digital-processing", "Цифровая обработка информации",
     "Представление сигналов, преобразования изображений и анализ результатов.",
     [("Сигналы", "Представление сигналов."), ("Изображения", "Цифровые преобразования.")]),
    ("second-teacher", "security", "Курс второго преподавателя",
     "Используется для проверки разграничения доступа.",
     [("Введение", "Пример модуля другого преподавателя.")]),
]


# Pillow рисует демонстрационную схему. Django получает её как ContentFile.
def diagram():
    canvas = Canvas.new("RGB", (760, 200), "#eaf2f6")
    draw = ImageDraw.Draw(canvas)
    font = None
    from PIL import ImageFont

    try:
        font = ImageFont.truetype("arial.ttf", 23)
    except OSError:
        pass
    labels = ["Дисциплина", "Курс", "Модуль", "Содержимое"] if font else ["Subject", "Course", "Module", "Content"]
    draw.line((96, 100, 664, 100), fill="#215a78", width=4)
    for index, label in enumerate(labels):
        x = 16 + index * 188
        draw.rounded_rectangle((x, 64, x + 160, 136), radius=9, fill="#215a78")
        draw.text((x + 80, 100), label, font=font, anchor="mm", fill="white")
    buffer = BytesIO()
    canvas.save(buffer, "PNG")
    return ContentFile(buffer.getvalue(), name="educa-structure.png")


# Django находит наследника BaseCommand по имени модуля и запускает manage.py seed_demo.
class Command(BaseCommand):
    help = "Загружает учебные данные и локальные демонстрационные учётные записи."

    # Записи демонстрационных данных создаются в одной транзакции базы.
    @transaction.atomic
    def handle(self, *args, **options):
        User = get_user_model()
        accounts = {}
        password = getattr(settings, "EDUCA_DEMO_PASSWORD", None)
        for username, names in {
            "admin": ("Администратор", "Educa"),
            "teacher": ("Сергей", "Терехов"),
            "teacher2": ("Второй", "Преподаватель"),
            "student": ("Демо", "Студент"),
        }.items():
            elevated = username == "admin"
            # get_or_create возвращает пользователя и признак создания. Пароль задаётся новой записи.
            user, created = User.objects.get_or_create(username=username, defaults={
                "first_name": names[0], "last_name": names[1],
                "is_superuser": elevated, "is_staff": elevated,
            })
            if created:
                # Пароль выбирают локально при создании первых учебных пользователей.
                if not password:
                    if not sys.stdin.isatty():
                        raise CommandError("Для запуска без терминала задайте EDUCA_DEMO_PASSWORD.")
                    password = getpass("Придумайте общий пароль для учебных записей (не менее 8 символов): ")
                    if len(password) < 8:
                        raise CommandError("Укажите не менее 8 символов.")
                user.set_password(password)
                user.save(update_fields=["password"])
            accounts[username] = user

        if settings.LAB_NUMBER >= 2:
            group, _ = Group.objects.get_or_create(name="Преподаватели")
            group.permissions.add(*Permission.objects.filter(content_type__app_label="courses"))
            for name in ("teacher", "teacher2"):
                if not accounts[name].is_superuser:
                    accounts[name].groups.add(group)

        # Дисциплины здесь создаются по slug. JSON-фикстуру можно загрузить отдельно командой loaddata subjects.
        subjects = {slug: Subject.objects.get_or_create(slug=slug, defaults={"title": title})[0]
                    for slug, title in SUBJECTS.items()}
        modules = {}
        for slug, subject, title, overview, entries in COURSES:
            # Курс ищется по slug. Если его ещё нет, передаются начальные поля и ссылки.
            course, _ = Course.objects.get_or_create(slug=slug, defaults={
                "subject": subjects[subject], "title": title, "overview": overview,
                "owner": accounts["teacher2" if slug == "second-teacher" else "teacher"],
            })
            for index, (heading, description) in enumerate(entries):
                module, _ = Module.objects.get_or_create(
                    course=course, title=heading, defaults={"description": description},
                )
                modules[slug, index] = module

        first = modules["educa", 0]
        self.add_item(first, Text, "Конспект занятия", content=(
            "Модели и полиморфизм\nДисциплины, курсы, модули и четыре типа материалов.\n\n"
            "В Educa каждый курс состоит из модулей. Модуль объединяет упорядоченные материалы. "
            "Полиморфная связь позволяет одинаково работать с текстом, файлом, изображением и видео."
        ))
        self.add_item(first, Image, "Структура учебной платформы", upload=diagram)
        self.add_item(first, File, "Памятка по Django", upload=lambda: ContentFile(
            "Django: модели, миграции и фикстуры.\npython manage.py loaddata subjects\n".encode("utf-8"),
            name="django-notes.txt",
        ))
        self.add_item(first, Video, "Демонстрация видеоматериала",
                      url="https://www.youtube.com/watch?v=F5mRW0jo-U4")
        for key in (("educa", 1), ("security", 0), ("security", 1),
                    ("digital-processing", 0), ("second-teacher", 0)):
            module = modules[key]
            self.add_item(module, Text, module.title, content=module.description)

        self.stdout.write(self.style.SUCCESS(
            f"Дисциплины: {Subject.objects.count()}, курсы: {Course.objects.count()}, "
            f"модули: {Module.objects.count()}, материалы: {Content.objects.count()}"
        ))

    # Вспомогательный метод получает модуль и класс материала явно, без доступа к экземпляру команды.
    @staticmethod
    def add_item(module, model, title, upload=None, **fields):
        owner = module.course.owner
        # Сохраняем поля конкретного вида материала. defaults используется при создании записи.
        item, created = model.objects.get_or_create(title=title, owner=owner, defaults=fields)
        if upload is not None and (created or not item.file or not item.file.storage.exists(item.file.name)):
            upload_file = upload()
            item.file.save(upload_file.name, upload_file)
        if not module.contents.filter(content_type__model=model._meta.model_name, object_id=item.pk).exists():
            Content.objects.create(module=module, item=item)
