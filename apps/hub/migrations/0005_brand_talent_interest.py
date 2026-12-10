import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("hub", "0004_alter_artistopportunity_category"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="BrandTalentInterest",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("brand_name", models.CharField(max_length=160)),
                ("contact_email", models.EmailField(max_length=254)),
                ("talent_key", models.CharField(max_length=80)),
                ("talent_name", models.CharField(max_length=160)),
                ("talent_category", models.CharField(blank=True, max_length=100)),
                ("source_url", models.URLField(blank=True, max_length=1000)),
                ("consented_at", models.DateTimeField()),
                ("is_active", models.BooleanField(default=True, help_text="Brands can withdraw an interest without deleting its history.")),
                ("review_status", models.CharField(choices=[("new", "New interest"), ("reviewing", "Reviewing"), ("contacted", "Brand contacted"), ("closed", "Closed")], default="new", max_length=12)),
                ("internal_notes", models.TextField(blank=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("submitted_by", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="brand_talent_interests", to=settings.AUTH_USER_MODEL)),
            ],
            options={
                "verbose_name": "Brand talent interest",
                "verbose_name_plural": "Brand talent interests",
                "ordering": ["-updated_at"],
            },
        ),
        migrations.AddConstraint(
            model_name="brandtalentinterest",
            constraint=models.UniqueConstraint(fields=("submitted_by", "brand_name", "talent_key"), name="hub_unique_brand_talent_interest"),
        ),
    ]
