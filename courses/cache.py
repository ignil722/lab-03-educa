from django.core.cache import cache
from django.core.cache.utils import make_template_fragment_key
from django.db import transaction

# Каталог кэшируется на 600 секунд. Студенческий шаблон задаёт тот же срок для фрагментов.
CACHE_SECONDS = 600
CATALOG_GENERATION = "courses:catalog:generation"


def invalidate(*, catalog=False, module_ids=(), using=None):
    # make_template_fragment_key формирует те же ключи, которые использует тег cache в шаблоне.
    keys = [make_template_fragment_key("module_contents", [pk]) for pk in set(module_ids)]
    if not catalog and not keys:
        return

    def clear():
        if catalog:
            cache.delete(CATALOG_GENERATION)
        if keys:
            cache.delete_many(keys)

    # Инвалидация выполняется после успешной фиксации изменений в базе.
    transaction.on_commit(clear, using=using)
