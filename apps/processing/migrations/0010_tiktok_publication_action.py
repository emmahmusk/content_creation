from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("processing", "0009_clip_caption_version")]

    operations = [
        migrations.AlterField(
            model_name="publicationjob",
            name="action",
            field=models.CharField(choices=[("draft", "Save draft"), ("tiktok_draft", "Send TikTok draft"), ("queue", "Queue"), ("schedule", "Schedule"), ("publish", "Publish now"), ("republish", "Republish")], max_length=20),
        ),
    ]
