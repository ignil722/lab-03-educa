from django.urls import path

from . import views
from .public import CourseDetailView, CourseListView

# Здесь определены адреса интерфейса преподавателя. Параметры из URL передаются методам представлений.
urlpatterns = [
    path("mine/", views.ManageCourseListView.as_view(), name="manage_course_list"),
    path("create/", views.CourseCreateView.as_view(), name="course_create"),
    path("<int:pk>/edit/", views.CourseUpdateView.as_view(), name="course_edit"),
    path("<int:pk>/delete/", views.CourseDeleteView.as_view(), name="course_delete"),
    path("<int:pk>/module/", views.CourseModuleUpdateView.as_view(), name="course_module_update"),
    path("module/<int:pk>/", views.ModuleContentListView.as_view(), name="module_content_list"),
    path("module/<int:module_id>/content/<str:kind>/create/", views.ContentCreateUpdateView.as_view(),
         name="module_content_create"),
    path("module/<int:module_id>/content/<str:kind>/<int:pk>/", views.ContentCreateUpdateView.as_view(),
         name="module_content_update"),
    path("content/<int:pk>/delete/", views.ContentDeleteView.as_view(), name="module_content_delete"),
    # JavaScript отправляет новый порядок модулей на этот адрес. Порядок материалов сохраняется отдельным маршрутом.
    path("module/order/", views.ModuleOrderView.as_view(), name="module_order"),
    path("content/order/", views.ContentOrderView.as_view(), name="content_order"),
    path("", CourseListView.as_view(), name="course_list"),
    # Django передаёт slug дисциплины в публичное представление каталога.
    path("subject/<slug:slug>/", CourseListView.as_view(), name="course_list_subject"),
    path("<slug:slug>/", CourseDetailView.as_view(), name="course_detail"),
]
