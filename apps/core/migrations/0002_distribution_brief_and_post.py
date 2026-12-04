from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0001_creator_partnership_media"),
        ("processing", "0010_tiktok_publication_action"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="DistributionBrief",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("status", models.CharField(choices=[("draft", "Draft"), ("approved", "Approved"), ("revoked", "Revoked")], default="draft", max_length=12)),
                ("allowed_accounts", models.TextField(help_text="Accounts permitted to publish this clip.")),
                ("platforms", models.CharField(max_length=160)),
                ("credit_line", models.CharField(max_length=240)),
                ("destination_url", models.URLField(blank=True)),
                ("caption_rules", models.TextField(blank=True)),
                ("posting_window", models.CharField(blank=True, max_length=160)),
                ("editing_rules", models.TextField(blank=True)),
                ("approved_at", models.DateTimeField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("clip", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="distribution_briefs", to="processing.clip")),
                ("creator", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="distribution_briefs", to=settings.AUTH_USER_MODEL)),
            ],
        ),
        migrations.CreateModel(
            name="DistributionPost",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("clipper_name", models.CharField(max_length=160)),
                ("account", models.CharField(max_length=160)),
                ("platform", models.CharField(max_length=80)),
                ("post_url", models.URLField()),
                ("posted_at", models.DateTimeField()),
                ("notes", models.TextField(blank=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("brief", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="posts", to="core.distributionbrief")),
            ],
        ),
    ]
