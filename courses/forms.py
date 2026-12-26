from django.forms import inlineformset_factory

from .models import Course, Module

# inlineformset_factory строит группу форм для модулей выбранного курса и разрешает их удаление.
ModuleFormSet = inlineformset_factory(
    Course, Module, fields=("title", "description"), extra=2, can_delete=True,
)
