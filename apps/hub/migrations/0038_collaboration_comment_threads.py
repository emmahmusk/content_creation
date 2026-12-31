from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("hub", "0037_collaborationideacomment"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.RemoveConstraint(
            model_name="collaborationideacomment",
            name="unique_collaboration_comment_per_user",
        ),
        migrations.AddField(
            model_name="collaborationideacomment",
            name="parent",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE,
                                    related_name="replies", to="hub.collaborationideacomment"),
        ),
        migrations.CreateModel(
            name="CollaborationIdeaCommentReaction",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("comment", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,
                                              related_name="reactions", to="hub.collaborationideacomment")),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to=settings.AUTH_USER_MODEL)),
            ],
            options={"constraints": [models.UniqueConstraint(fields=("user", "comment"),
                                                               name="unique_collaboration_comment_reaction")]},
        ),
    ]
