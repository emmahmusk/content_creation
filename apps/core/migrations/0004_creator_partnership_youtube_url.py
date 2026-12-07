from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0003_distributionagreementacceptance")]

    operations = [
        migrations.AddField(
            model_name="creatorpartnershipmedia",
            name="youtube_url",
            field=models.URLField(blank=True, help_text="Optional HTTPS YouTube video link. When set, it appears on the page instead of the uploaded video. Clear it to use Cloudinary again.", max_length=1000),
        ),
    ]
