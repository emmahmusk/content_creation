from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("hub", "0014_collaborationidea_fight_kind")]

    operations = [
        migrations.AlterField(model_name="collaborationidea", name="kind", field=models.CharField(choices=[("artists", "Artist + artist"), ("brand", "Brand + artist, celebrity or creator"), ("brands", "Brand + brand"), ("fight", "Celebrity fight in the ring"), ("podcast", "Podcast, show or interview"), ("debate", "Intellectual debate")], max_length=16)),
        migrations.AddField(model_name="collaborationidea", name="show_directory_id", field=models.CharField(blank=True, max_length=32)),
    ]
