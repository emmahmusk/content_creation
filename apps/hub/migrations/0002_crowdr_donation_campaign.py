from django.db import migrations, models


OLD_DONATION_URL = "https://selar.com/kraftaa-donate"
NEW_DONATION_URL = "https://www.oncrowdr.com/explore/c/help-kraftaa-setup-the-best-technology-for-creators"


def update_default_campaign_url(apps, schema_editor):
    HubSettings = apps.get_model("hub", "HubSettings")
    HubSettings.objects.filter(donation_url=OLD_DONATION_URL).update(donation_url=NEW_DONATION_URL)


def restore_default_campaign_url(apps, schema_editor):
    HubSettings = apps.get_model("hub", "HubSettings")
    HubSettings.objects.filter(donation_url=NEW_DONATION_URL).update(donation_url=OLD_DONATION_URL)


class Migration(migrations.Migration):
    dependencies = [
        ("hub", "0001_initial"),
    ]

    operations = [
        migrations.AlterField(
            model_name="hubsettings",
            name="donation_url",
            field=models.URLField(
                default=NEW_DONATION_URL,
                max_length=500,
            ),
        ),
        migrations.RunPython(update_default_campaign_url, restore_default_campaign_url),
    ]
