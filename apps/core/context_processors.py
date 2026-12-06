from apps.orders.models import ContentOrder


def navigation(request):
    if not request.user.is_authenticated:
        return {"nav_has_projects": False}
    return {"nav_has_projects": ContentOrder.objects.filter(customer_id=request.user.pk).exists()}
