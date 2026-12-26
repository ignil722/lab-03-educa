import os
from pathlib import Path

from django.core.management.utils import get_random_secret_key

BASE_DIR = Path(__file__).resolve().parent.parent
# Секрет создаётся только на этом компьютере и не попадает в Git.
SECRET_KEY = os.getenv("DJANGO_SECRET_KEY")
if not SECRET_KEY:
    secret_path = BASE_DIR / ".django-secret"
    if not secret_path.exists():
        secret_path.write_text(get_random_secret_key(), encoding="utf-8")
    SECRET_KEY = secret_path.read_text(encoding="utf-8").strip()
EDUCA_DEMO_PASSWORD = os.getenv("EDUCA_DEMO_PASSWORD")
DEBUG = os.getenv("DJANGO_DEBUG", "1") == "1"
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "[::1]"]
# Здесь Django получает список встроенных и учебных приложений.
INSTALLED_APPS = [
    "django.contrib.admin", "django.contrib.auth", "django.contrib.contenttypes",
    "django.contrib.sessions", "django.contrib.messages", "django.contrib.staticfiles",
    "courses.apps.CoursesConfig",
]
# Промежуточные обработчики подготавливают сессию, проверяют CSRF и определяют пользователя.
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware", "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware", "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware", "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
# Django начинает поиск обработчика URL с этого модуля.
ROOT_URLCONF = "educa.urls"
# Настройки задают папки шаблонов и переменные, доступные им при обработке запроса.
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [BASE_DIR / "templates"], "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request", "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages", "courses.context.lab_info",
    ]},
}]
# По умолчанию используется SQLite-файл этой лабораторной. EDUCA_DB позволяет указать отдельную базу.
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": os.getenv("EDUCA_DB", BASE_DIR / "db.sqlite3")}}
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": f"django.contrib.auth.password_validation.{name}"}
    for name in ("UserAttributeSimilarityValidator", "MinimumLengthValidator",
                 "CommonPasswordValidator", "NumericPasswordValidator")
]
LANGUAGE_CODE = "ru"
TIME_ZONE = "Europe/Moscow"
USE_I18N = True
USE_TZ = True
STATIC_URL = "/static/"
MEDIA_URL = "/media/"
# Загруженные файлы хранятся в этой папке. В базе сохраняются имена файлов.
MEDIA_ROOT = Path(os.getenv("EDUCA_MEDIA", BASE_DIR / "media"))
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
LOGIN_REDIRECT_URL = "/students/courses/"
LAB_NUMBER = 3
INSTALLED_APPS += ["students", "embed_video"]
# LocMemCache хранит данные в памяти текущего процесса Django.
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "educa-lab-3"}}

