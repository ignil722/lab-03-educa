from django.db.models.signals import post_delete, post_save, pre_save
from django.dispatch import receiver

from .cache import invalidate
from .models import Content, Course, File, Image, Module, Subject, Text, Video


# Изменение курса или дисциплины сбрасывает версию каталога.
@receiver(post_save, sender=Course)
@receiver(post_delete, sender=Course)
@receiver(post_save, sender=Subject)
@receiver(post_delete, sender=Subject)
def catalog_changed(sender, instance, using, **kwargs):
    invalidate(catalog=True, using=using)


# Изменение модуля влияет на каталог и на кэш его материалов.
@receiver(post_save, sender=Module)
@receiver(post_delete, sender=Module)
def module_changed(sender, instance, using, **kwargs):
    invalidate(catalog=True, module_ids=[instance.pk], using=using)


# Перед сохранением запоминаем прежний модуль, чтобы очистить оба фрагмента при переносе.
@receiver(pre_save, sender=Content)
def capture_previous_module(sender, instance, using, **kwargs):
    instance.previous_module_id = (sender.objects.using(using).filter(pk=instance.pk)
                                   .values_list("module_id", flat=True).first()) if instance.pk else None


# При изменении связи очищаем кэш текущего и, если нужно, прежнего модуля.
@receiver(post_save, sender=Content)
@receiver(post_delete, sender=Content)
def content_changed(sender, instance, using, **kwargs):
    module_ids = [instance.module_id]
    if previous := getattr(instance, "previous_module_id", None):
        module_ids.append(previous)
    invalidate(module_ids=module_ids, using=using)


# Когда меняется сам материал, находим связанные модули и очищаем их фрагменты.
@receiver(post_save, sender=Text)
@receiver(post_save, sender=File)
@receiver(post_save, sender=Image)
@receiver(post_save, sender=Video)
def material_changed(sender, instance, using, **kwargs):
    modules = instance.links.using(using).values_list("module_id", flat=True)
    invalidate(module_ids=modules, using=using)
