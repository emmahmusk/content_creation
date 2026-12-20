import decimal

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("hub", "0008_brandbrief_fan_scout_attribution"),
        ("referrals", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="FanScoutCommission",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("currency", models.CharField(choices=[("NGN", "NGN"), ("USD", "USD")], max_length=3)),
                ("connection_fee", models.DecimalField(decimal_places=2, max_digits=14)),
                ("rate", models.DecimalField(decimal_places=2, default=decimal.Decimal("20.00"), max_digits=5)),
                ("amount", models.DecimalField(decimal_places=2, max_digits=14)),
                ("earned_at", models.DateTimeField()),
                ("available_at", models.DateTimeField(db_index=True)),
                ("brief", models.OneToOneField(on_delete=django.db.models.deletion.PROTECT, related_name="fan_scout_commission", to="hub.brandbrief")),
                ("partner", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="fan_scout_commissions", to="referrals.referralpartner")),
            ],
            options={"ordering": ["-earned_at", "-pk"]},
        ),
        migrations.CreateModel(
            name="FanScoutCommissionReversal",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("amount", models.DecimalField(decimal_places=2, max_digits=14)),
                ("reason", models.CharField(max_length=240)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("commission", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="reversals", to="referrals.fanscoutcommission")),
                ("created_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL)),
            ],
        ),
        migrations.AddConstraint(
            model_name="fanscoutcommission",
            constraint=models.CheckConstraint(condition=models.Q(("connection_fee__gt", 0)), name="positive_fan_scout_fee"),
        ),
        migrations.AddConstraint(
            model_name="fanscoutcommission",
            constraint=models.CheckConstraint(condition=models.Q(("amount__gt", 0)), name="positive_fan_scout_commission"),
        ),
        migrations.AddConstraint(
            model_name="fanscoutcommissionreversal",
            constraint=models.CheckConstraint(condition=models.Q(("amount__gt", 0)), name="positive_fan_scout_reversal"),
        ),
    ]
