from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ("hub", "0007_brandbrief_sprint_requested"),
        ("referrals", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="brandbrief",
            name="fan_scout_talent",
            field=models.CharField(blank=True, max_length=160),
        ),
        migrations.AddField(
            model_name="brandbrief",
            name="fan_scout_partner",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="fan_scout_briefs", to="referrals.referralpartner"),
        ),
    ]
