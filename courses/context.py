from django.conf import settings


def lab_info(request):
    return {"lab_number": settings.LAB_NUMBER}
