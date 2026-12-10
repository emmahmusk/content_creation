from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("hub", "0005_brand_talent_interest")]

    operations = [
        migrations.AddField(
            model_name="brandtalentinterest",
            name="talent_image_url",
            field=models.URLField(blank=True, max_length=1000),
        ),
        migrations.AddField(
            model_name="brandtalentinterest",
            name="talent_image_public_id",
            field=models.CharField(blank=True, max_length=255),
        ),
        migrations.AddField(
            model_name="brandtalentinterest",
            name="talent_image_source_url",
            field=models.URLField(blank=True, max_length=1000),
        ),
        migrations.AddField(
            model_name="brandtalentinterest",
            name="talent_image_credit",
            field=models.CharField(blank=True, max_length=240),
        ),
        migrations.AddField(
            model_name="brandtalentinterest",
            name="talent_image_license",
            field=models.CharField(blank=True, max_length=80),
        ),
    ]
