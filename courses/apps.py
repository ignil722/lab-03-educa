from django.apps import AppConfig


class CoursesConfig(AppConfig):
    name = "courses"
    verbose_name = "Учебная платформа"

    # После загрузки приложения импортируем обработчики сигналов, чтобы Django их зарегистрировал.
    def ready(self):
        from . import signals  # noqa: F401

