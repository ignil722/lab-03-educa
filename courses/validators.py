from django.core.exceptions import ValidationError


def validate_course_slug(value):
    if value in {"mine", "create"}:
        raise ValidationError("Этот slug зарезервирован. Введите другое значение.")
