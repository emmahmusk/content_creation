from django.db import migrations, models


def correct_snapshot(apps, schema_editor):
    HubSettings = apps.get_model("hub", "HubSettings")
    # Preserve staff edits. Only correct the original supplied default pair.
    HubSettings.objects.filter(brands_onboarded=150, creators_onboarded=70).update(
        brands_onboarded=70, creators_onboarded=150
    )


class Migration(migrations.Migration):
    dependencies = [("hub", "0011_collaborationidea_first_wikidata_id_and_more")]
    operations = [
        migrations.AlterField(model_name="hubsettings", name="brands_onboarded", field=models.PositiveIntegerField(default=70)),
        migrations.AlterField(model_name="hubsettings", name="creators_onboarded", field=models.PositiveIntegerField(default=150)),
        migrations.RunPython(correct_snapshot, migrations.RunPython.noop),
    ]

