from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("hub", "0027_alter_brandbrief_fan_scout_fee_refunded_at")]

    operations = [
        migrations.AlterField(
            model_name="collaborationidea",
            name="kind",
            field=models.CharField(choices=[
                ("artists", "Artist + artist"),
                ("brand", "Brand + artist, celebrity or creator"),
                ("brands", "Brand + brand"),
                ("fight", "Celebrity fight in the ring"),
                ("podcast", "Podcast, show or stream"),
                ("debate", "Intellectual debate"),
            ], max_length=16),
        ),
        migrations.AddField(
            model_name="collaborationidea",
            name="is_twitch_stream",
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name="collaborationidea",
            name="twitch_channel_id",
            field=models.CharField(blank=True, max_length=32),
        ),
    ]
