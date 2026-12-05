import django


def app_info(request):
    return {'django_version': django.get_version()}
