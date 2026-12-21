from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("hub", "0020_debate_wikidata_stage"),
    ]

    operations = [
        migrations.AddField(
            model_name="collaborationidea",
            name="reason_keys",
            field=models.JSONField(blank=True, default=list, help_text="Selected category prompts shown on the public board."),
        ),
        migrations.AddField(
            model_name="collaborationidea",
            name="idea_detail",
            field=models.TextField(blank=True, help_text="The submitter's own words, shown only after review.", max_length=3000),
        ),
    ]
