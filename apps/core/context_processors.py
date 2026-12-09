from apps.orders.models import ContentOrder
from django.conf import settings


def navigation(request):
    context = {
        "public_base_url": settings.KRAFTAA_PUBLIC_BASE_URL,
        "collab_lab_available": True,
    }
    if not request.user.is_authenticated:
        return {**context, "nav_has_projects": False}
    return {**context, "nav_has_projects": ContentOrder.objects.filter(customer_id=request.user.pk).exists()}
