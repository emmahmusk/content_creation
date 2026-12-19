from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("hub", "0006_brand_talent_interest_cloudinary_image"),
    ]

    operations = [
        migrations.AddField(
            model_name="brandbrief",
            name="sprint_requested",
            field=models.BooleanField(default=False),
        ),
    ]
