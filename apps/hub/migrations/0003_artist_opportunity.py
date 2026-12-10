from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("hub", "0002_crowdr_donation_campaign")]

    operations = [
        migrations.CreateModel(
            name="ArtistOpportunity",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=160)),
                ("image_url", models.URLField(blank=True, help_text="HTTPS image URL. Use the direct Cloudinary upload control for uploads. Only use images you have permission to publish.", max_length=1000)),
                ("profile_url", models.URLField(blank=True, help_text="Optional official artist or Spotify profile link.", max_length=1000)),
                ("category", models.CharField(blank=True, max_length=100)),
                ("summary", models.CharField(blank=True, help_text="A short audience or collaboration note for brands.", max_length=240)),
                ("is_published", models.BooleanField(default=True)),
                ("display_order", models.PositiveSmallIntegerField(default=100)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={
                "verbose_name": "Artist opportunity",
                "verbose_name_plural": "Artist opportunities",
                "ordering": ["display_order", "name"],
            },
        ),
    ]
