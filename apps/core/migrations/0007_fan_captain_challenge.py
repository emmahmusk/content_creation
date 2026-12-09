import uuid
from datetime import datetime, timedelta, timezone

from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


def create_december_challenge(apps, schema_editor):
    Challenge = apps.get_model("core", "FanCaptainChallenge")
    Challenge.objects.using(schema_editor.connection.alias).get_or_create(
        slug="detty-december-2026",
        defaults={
            "title": "Detty December Fan Captain",
            "starts_at": datetime(2026, 12, 1, tzinfo=timezone(timedelta(hours=1))),
            "closes_at": datetime(2027, 1, 1, tzinfo=timezone(timedelta(hours=1))),
            "is_active": True,
        },
    )


class Migration(migrations.Migration):
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("core", "0006_collab_member_vote"),
    ]

    operations = [
        migrations.CreateModel(
            name="FanCaptainChallenge",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("slug", models.SlugField(max_length=64, unique=True)),
                ("title", models.CharField(default="Detty December Fan Captain", max_length=120)),
                ("starts_at", models.DateTimeField(blank=True, null=True)),
                ("closes_at", models.DateTimeField(blank=True, null=True)),
                ("prize_details", models.TextField(blank=True, help_text="Publish only confirmed prize details and eligibility terms.")),
                ("is_active", models.BooleanField(default=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.CreateModel(
            name="FanCaptainCampaign",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("token", models.UUIDField(default=uuid.uuid4, editable=False, unique=True)),
                ("artist_id", models.CharField(db_index=True, max_length=36)),
                ("artist_name", models.CharField(max_length=160)),
                ("artist_image_url", models.URLField(blank=True, max_length=1000)),
                ("sample_name", models.SlugField(max_length=50)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("captain", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="fan_captain_campaigns", to=settings.AUTH_USER_MODEL)),
                ("challenge", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="campaigns", to="core.fancaptainchallenge")),
            ],
        ),
        migrations.CreateModel(
            name="FanCaptainReferral",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("artist_id", models.CharField(max_length=36)),
                ("attributed_at", models.DateTimeField(auto_now_add=True)),
                ("campaign", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="referrals", to="core.fancaptaincampaign")),
                ("challenge", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="mobilized_voters", to="core.fancaptainchallenge")),
                ("voter", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="fan_captain_attributions", to=settings.AUTH_USER_MODEL)),
            ],
        ),
        migrations.AddConstraint(
            model_name="fancaptaincampaign",
            constraint=models.UniqueConstraint(fields=("challenge", "captain"), name="unique_fan_captain_per_challenge"),
        ),
        migrations.AddIndex(
            model_name="fancaptaincampaign",
            index=models.Index(fields=["challenge", "artist_id"], name="fan_captain_artist_idx"),
        ),
        migrations.AddConstraint(
            model_name="fancaptainreferral",
            constraint=models.UniqueConstraint(fields=("challenge", "artist_id", "voter"), name="unique_fan_vote_attribution"),
        ),
        migrations.AddIndex(
            model_name="fancaptainreferral",
            index=models.Index(fields=["challenge", "campaign"], name="fan_referral_campaign_idx"),
        ),
        migrations.RunPython(create_december_challenge, migrations.RunPython.noop),
    ]
