from django.conf import settings
from django.db import models

class CustomerProfile(models.Model):
    class Audience(models.TextChoices):
        FAN = "fan", "Fan / Kraftaan"
        CREATOR = "creator", "Creator, artist or podcaster"
        BRAND = "brand", "Brand or event team"
        CLIPPING_AGENCY = "clipping_agency", "Clipping agency"
        HIGH_VOLUME_CLIPPER = "high_volume_clipper", "High-volume clipper"
        PODCAST_AGENCY = "podcast_agency", "Podcast clipping agency"
        SOCIAL_AGENCY = "social_agency", "Social media agency"
        CREATOR_LIBRARY = "creator_library", "Creator with a content library"
        COURSE_COMMUNITY = "course_community", "Clipping course or community"
        BEGINNER_CLIPPER = "beginner_clipper", "Individual beginner clipper"
        OTHER = "other", "Other"
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="customer_profile")
    organization = models.CharField(max_length=160, blank=True)
    audience_type = models.CharField(max_length=32, choices=Audience.choices, default=Audience.OTHER)
    website = models.URLField(blank=True)
    timezone = models.CharField(max_length=64, default="Africa/Lagos")
    created_at = models.DateTimeField(auto_now_add=True)
    def __str__(self):
        return self.organization or self.user.get_username()


class SocialHandle(models.Model):
    class Platform(models.TextChoices):
        YOUTUBE = "youtube", "YouTube"
        INSTAGRAM = "instagram", "Instagram"
        TIKTOK = "tiktok", "TikTok"
        X = "x", "X / Twitter"
        LINKEDIN = "linkedin", "LinkedIn"
        FACEBOOK = "facebook", "Facebook"
        THREADS = "threads", "Threads"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="social_handles")
    platform = models.CharField(max_length=20, choices=Platform.choices)
    handle = models.CharField(max_length=160)
    hub_verified = models.BooleanField(
        default=False,
        help_text="Kraftaa staff reviewed this public profile and confirmed it is a credible match for the creator.",
    )
    hub_verified_at = models.DateTimeField(null=True, blank=True)
    hub_verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="verified_creator_social_handles",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["platform"]
        constraints = [models.UniqueConstraint(fields=["user", "platform"], name="unique_user_social_platform")]

    def clean(self):
        from django.core.exceptions import ValidationError
        value = self.handle.strip()
        if not value:
            raise ValidationError({"handle": "Enter a social handle or profile URL."})
        self.handle = value

    def __str__(self):
        return f"{self.get_platform_display()}: {self.handle}"


class YouTubeAccount(models.Model):
    """A user's OAuth-authorized YouTube channel. Token values are encrypted at rest."""
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="youtube_account")
    channel_id = models.CharField(max_length=80)
    channel_title = models.CharField(max_length=160, blank=True)
    access_token_encrypted = models.TextField()
    refresh_token_encrypted = models.TextField(blank=True)
    token_expiry = models.DateTimeField(null=True, blank=True)
    scopes = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.channel_title or self.channel_id


class TikTokAccount(models.Model):
    """A user's TikTok OAuth grant. Tokens are encrypted before storage."""
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="tiktok_account")
    open_id = models.CharField(max_length=80)
    display_name = models.CharField(max_length=160, blank=True)
    username = models.CharField(max_length=160, blank=True)
    avatar_url = models.URLField(blank=True, max_length=1000)
    access_token_encrypted = models.TextField()
    refresh_token_encrypted = models.TextField(blank=True)
    access_token_expires_at = models.DateTimeField(null=True, blank=True)
    refresh_token_expires_at = models.DateTimeField(null=True, blank=True)
    scopes = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.display_name or self.username or self.open_id
