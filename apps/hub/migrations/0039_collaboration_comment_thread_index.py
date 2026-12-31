from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("hub", "0038_collaboration_comment_threads")]

    operations = [
        migrations.AddIndex(
            model_name="collaborationideacomment",
            index=models.Index(
                fields=["pairing_key", "parent", "is_visible", "-created_at"],
                name="hub_comment_thread_idx",
            ),
        ),
    ]
