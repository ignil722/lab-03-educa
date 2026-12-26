from django import forms

from courses.models import Course


# Form проверяет отправленный ID. ModelChoiceField возвращает объект курса в cleaned_data.
class CourseEnrollForm(forms.Form):
    course = forms.ModelChoiceField(queryset=Course.objects.all(), widget=forms.HiddenInput)
