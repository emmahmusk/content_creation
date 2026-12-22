from django.apps import AppConfig


class HubConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.hub"
    verbose_name = "Creator and Brand Hub"

    def ready(self):
        from . import signals  # noqa: F401
