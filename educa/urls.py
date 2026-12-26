from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path

from courses.public import CourseListView
from students.views import staff_media

admin.site.site_header = "Educa — администрирование"

# Маршруты связывают адреса с представлениями. as_view() превращает класс в обработчик запроса.
urlpatterns = [
    path("", CourseListView.as_view(), name="home"),
    path("admin/", admin.site.urls),
    # Встроенный LoginView проверяет форму входа и создаёт сеанс пользователя.
    path("accounts/login/", auth_views.LoginView.as_view(), name="login"),
    # Встроенный LogoutView завершает сеанс при POST-запросе.
    path("accounts/logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("courses/", include("courses.urls")),
    # include передаёт пути с префиксом students/ маршрутам студенческого приложения.
    path("students/", include("students.urls")),
    # Путь файла передаётся обработчику, который проверяет владельца или права суперпользователя.
    path("media/<path:name>", staff_media, name="staff_media"),
]
