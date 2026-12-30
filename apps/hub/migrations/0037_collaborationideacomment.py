from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("hub", "0036_alter_creatorprofile_audience"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="CollaborationIdeaComment",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("pairing_key", models.CharField(max_length=64)),
                ("body", models.TextField(max_length=300)),
                ("is_visible", models.BooleanField(default=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.AddConstraint(
            model_name="collaborationideacomment",
            constraint=models.UniqueConstraint(fields=("user", "pairing_key"), name="unique_collaboration_comment_per_user"),
        ),
        migrations.AddIndex(
            model_name="collaborationideacomment",
            index=models.Index(fields=["pairing_key", "-created_at"], name="hub_comment_pair_created_idx"),
        ),
    ]
