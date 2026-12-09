from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0005_tiktokaccount"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name="socialhandle",
            name="hub_verified",
            field=models.BooleanField(
                default=False,
                help_text="Kraftaa staff reviewed this public profile and confirmed it is a credible match for the creator.",
            ),
        ),
        migrations.AddField(
            model_name="socialhandle",
            name="hub_verified_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="socialhandle",
            name="hub_verified_by",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="verified_creator_social_handles",
                to=settings.AUTH_USER_MODEL,
            ),
        ),
    ]
