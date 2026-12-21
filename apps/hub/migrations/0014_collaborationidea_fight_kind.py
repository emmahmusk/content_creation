from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("hub", "0013_collaborationidea_public_approved_and_more"),
    ]

    operations = [
        migrations.AlterField(
            model_name="collaborationidea",
            name="kind",
            field=models.CharField(
                choices=[
                    ("artists", "Artist + artist"),
                    ("brand", "Brand + artist, celebrity or creator"),
                    ("brands", "Brand + brand"),
                    ("fight", "Celebrity fight in the ring"),
                ],
                max_length=16,
            ),
        ),
    ]
