from django import template

register = template.Library()


@register.filter
# Шаблон получает имя модели материала для ссылки на форму его редактирования.
def model_name(item):
    return item._meta.model_name if item is not None else ""


# Тег вызывает render у конкретного типа материала и возвращает HTML в шаблон.
@register.simple_tag
def render_item(item, content):
    return item.render(content)

