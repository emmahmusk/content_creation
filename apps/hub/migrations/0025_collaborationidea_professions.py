from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("hub", "0024_collaborationidea_debate_topic")]

    operations = [
        migrations.AddField(
            model_name="collaborationidea",
            name="first_profession",
            field=models.CharField(blank=True, max_length=80),
        ),
        migrations.AddField(
            model_name="collaborationidea",
            name="second_profession",
            field=models.CharField(blank=True, max_length=80),
        ),
    ]
