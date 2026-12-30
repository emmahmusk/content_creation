from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('accounts', '0006_socialhandle_hub_verification')]
    operations = [
        migrations.AlterField(
            model_name='customerprofile', name='audience_type',
            field=models.CharField(default='other', max_length=32, choices=[
                ('fan', 'Fan / Kraftaan'),
                ('creator', 'Creator, artist or podcaster'),
                ('brand', 'Brand or event team'),
                ('clipping_agency', 'Clipping agency'),
                ('high_volume_clipper', 'High-volume clipper'),
                ('podcast_agency', 'Podcast clipping agency'),
                ('social_agency', 'Social media agency'),
                ('creator_library', 'Creator with a content library'),
                ('course_community', 'Clipping course or community'),
                ('beginner_clipper', 'Individual beginner clipper'),
                ('other', 'Other'),
            ]),
        ),
    ]
