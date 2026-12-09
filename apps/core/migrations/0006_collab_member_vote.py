import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("core", "0005_collab_artist_snapshot_and_votes"),
    ]

    operations = [
        migrations.CreateModel(
            name="CollabMemberVote",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("poll_key", models.CharField(db_index=True, max_length=64)),
                ("sample_name", models.SlugField(max_length=50)),
                ("artist_id", models.CharField(db_index=True, max_length=36)),
                ("artist_name", models.CharField(max_length=160)),
                ("artist_image_url", models.URLField(blank=True, max_length=1000)),
                ("recording_id", models.CharField(max_length=36)),
                ("recording_title", models.CharField(max_length=300)),
                ("collaborator_names", models.JSONField(blank=True, default=list)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="collab_current_favorites", to=settings.AUTH_USER_MODEL)),
            ],
        ),
        migrations.AddConstraint(
            model_name="collabmembervote",
            constraint=models.UniqueConstraint(fields=("poll_key", "user"), name="unique_collab_member_favorite"),
        ),
        migrations.AddIndex(
            model_name="collabmembervote",
            index=models.Index(fields=["artist_id", "recording_id"], name="collab_member_artist_track_idx"),
        ),
    ]
