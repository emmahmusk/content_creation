from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("hub", "0008_brandbrief_fan_scout_attribution"),
    ]

    operations = [
        migrations.AddField(
            model_name="brandbrief",
            name="fan_scout_fee_currency",
            field=models.CharField(blank=True, choices=[("NGN", "NGN"), ("USD", "USD")], help_text="Finance record only. Set the currency of Kraftaa's connection fee.", max_length=3),
        ),
        migrations.AddField(
            model_name="brandbrief",
            name="fan_scout_connection_fee",
            field=models.DecimalField(blank=True, decimal_places=2, help_text="Finance record only. Excludes talent, travel and production fees.", max_digits=14, null=True),
        ),
        migrations.AddField(
            model_name="brandbrief",
            name="fan_scout_fee_received_at",
            field=models.DateTimeField(blank=True, help_text="Set only after the agreed Kraftaa connection fee is confirmed received.", null=True),
        ),
        migrations.AddField(
            model_name="brandbrief",
            name="fan_scout_introduction_completed_at",
            field=models.DateTimeField(blank=True, help_text="When the introduction is completed, a 20% Fan Scout reward enters the 30-day review hold.", null=True),
        ),
        migrations.AddField(
            model_name="brandbrief",
            name="fan_scout_fee_refunded_at",
            field=models.DateTimeField(blank=True, help_text="Record a full connection-fee refund. Any Fan Scout reward from this brief is reversed.", null=True),
        ),
    ]
