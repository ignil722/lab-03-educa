from django.db import models


# Наследуем тип неотрицательного целого числа и добавляем автоматическое назначение позиции.
class OrderField(models.PositiveIntegerField):
    def __init__(self, *args, for_fields=(), **kwargs):
        # Список полей задаёт группу нумерации, например модули одного курса.
        self.for_fields = for_fields
        super().__init__(*args, **kwargs)

    # Django использует этот метод, чтобы воспроизвести поле в миграции.
    def deconstruct(self):
        name, path, args, kwargs = super().deconstruct()
        kwargs["for_fields"] = self.for_fields
        return name, path, args, kwargs

    # Перед записью модели вычисляем порядок, только если он ещё не задан.
    def pre_save(self, model_instance, add):
        value = super().pre_save(model_instance, add)
        if value is None:
            parent = {field: getattr(model_instance, field) for field in self.for_fields}
            queryset = self.model.objects.using(model_instance._state.db).filter(**parent)
            # Ищем максимальную позицию внутри группы. Первый элемент получает номер 0.
            last = queryset.aggregate(last=models.Max(self.attname))["last"]
            value = 0 if last is None else last + 1
            setattr(model_instance, self.attname, value)
        return value
