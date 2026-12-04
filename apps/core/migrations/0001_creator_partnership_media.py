from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True
    dependencies = []
    operations = [
        migrations.CreateModel(
            name="CreatorPartnershipMedia",
            fields=[
                ("id", models.PositiveSmallIntegerField(default=1, editable=False, primary_key=True, serialize=False)),
                ("title", models.CharField(default="Creator Partnership Introduction", max_length=160)),
                ("cloudinary_public_id", models.CharField(blank=True, max_length=255)),
                ("video_url", models.URLField(blank=True, max_length=1000)),
                ("poster_url", models.URLField(blank=True, max_length=1000)),
                ("captions_url", models.URLField(blank=True, max_length=1000)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={"verbose_name": "Creator partnership video", "verbose_name_plural": "Creator partnership video"},
        ),
    ]
