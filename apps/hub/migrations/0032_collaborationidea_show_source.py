from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("hub", "0031_collaborationidea_is_youtube_show_and_more")]

    operations = [
        migrations.AddField(
            model_name="collaborationidea",
            name="first_source",
            field=models.CharField(blank=True, max_length=16),
        ),
        migrations.AddField(
            model_name="collaborationidea",
            name="show_source",
            field=models.CharField(blank=True, max_length=16),
        ),
    ]
