from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0004_creator_partnership_youtube_url")]

    operations = [
        migrations.CreateModel(
            name="CollabArtistSnapshot",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("slug", models.SlugField(max_length=50, unique=True)),
                ("data", models.JSONField()),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={
                "verbose_name": "Collab Clash artist file",
                "verbose_name_plural": "Collab Clash artist files",
            },
        ),
        migrations.CreateModel(
            name="CollabVote",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("poll_key", models.CharField(db_index=True, max_length=64)),
                ("voter_key", models.CharField(max_length=64)),
                ("recording_id", models.CharField(max_length=36)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
        ),
        migrations.AddConstraint(
            model_name="collabvote",
            constraint=models.UniqueConstraint(fields=("poll_key", "voter_key"), name="unique_collab_vote_per_session"),
        ),
        migrations.AddIndex(
            model_name="collabvote",
            index=models.Index(fields=["poll_key", "recording_id"], name="collab_vote_tally_idx"),
        ),
    ]
