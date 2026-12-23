from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("hub", "0032_collaborationidea_show_source")]

    operations = [
        migrations.AddField(model_name="collaborationidea", name="first_youtube_channel_id",
                            field=models.CharField(blank=True, max_length=32)),
        migrations.AddField(model_name="collaborationidea", name="second_source",
                            field=models.CharField(blank=True, max_length=16)),
        migrations.AddField(model_name="collaborationidea", name="second_youtube_channel_id",
                            field=models.CharField(blank=True, max_length=32)),
    ]
