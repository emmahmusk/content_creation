from django import forms

from apps.processing.models import Clip
from .models import DistributionBrief, DistributionPost


class DistributionBriefForm(forms.ModelForm):
    PLATFORM_CHOICES = (
        ("TikTok", "TikTok"), ("Instagram", "Instagram"), ("YouTube", "YouTube"),
        ("Facebook", "Facebook"), ("X", "X"), ("Threads", "Threads"),
        ("Snapchat", "Snapchat"), ("LinkedIn", "LinkedIn"), ("WhatsApp", "WhatsApp"),
    )
    platforms = forms.MultipleChoiceField(
        choices=PLATFORM_CHOICES,
        widget=forms.CheckboxSelectMultiple,
        label="Where can it be posted?",
        help_text="Choose all the places your clipper can post this clip.",
    )
    other_platforms = forms.CharField(
        required=False,
        max_length=100,
        label="Another app? (optional)",
        help_text="Write another app name here. Separate more than one with commas.",
        widget=forms.TextInput(attrs={"placeholder": "For example, Telegram"}),
    )

    class Meta:
        model = DistributionBrief
        fields = ["clip", "allowed_accounts", "platforms", "credit_line", "destination_url", "posting_window", "caption_rules", "editing_rules"]
        help_texts = {
            "clip": "Choose a finished clip from one of your projects.",
            "allowed_accounts": "Add the exact @username your clipper will use. Put each account on a new line.",
            "credit_line": "For example: Follow @myname for more.",
        }
        widgets = {
            "allowed_accounts": forms.Textarea(attrs={"rows": 2, "placeholder": "@clippername"}),
            "credit_line": forms.TextInput(attrs={"placeholder": "Follow @yourname for more"}),
            "destination_url": forms.URLInput(attrs={"placeholder": "https://..."}),
            "posting_window": forms.TextInput(attrs={"placeholder": "For example, this week"}),
            "caption_rules": forms.Textarea(attrs={"rows": 2, "placeholder": "Words or tags to include"}),
            "editing_rules": forms.Textarea(attrs={"rows": 2, "placeholder": "Anything the clipper must keep or avoid"}),
        }

    def __init__(self, *args, creator, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["clip"].queryset = Clip.objects.filter(order__customer=creator, status__in=[Clip.Status.RENDERED, Clip.Status.APPROVED]).select_related("order")
        self.fields["clip"].label_from_instance = lambda clip: f"{clip.order.title} · {clip.title}"
        if self.instance and self.instance.pk and not self.is_bound:
            stored = [platform.strip() for platform in self.instance.platforms.split(",") if platform.strip()]
            known = {value for value, _ in self.PLATFORM_CHOICES}
            self.initial["platforms"] = [platform for platform in stored if platform in known]
            self.initial["other_platforms"] = ", ".join(platform for platform in stored if platform not in known)

    def clean(self):
        cleaned = super().clean()
        selected = cleaned.get("platforms", [])
        additional = [name.strip() for name in cleaned.get("other_platforms", "").split(",") if name.strip()]
        if selected or additional:
            platforms, seen = [], set()
            for platform in [*selected, *additional]:
                normalized = platform.casefold()
                if normalized not in seen:
                    platforms.append(platform)
                    seen.add(normalized)
            value = ", ".join(platforms)
            if len(value) > 160:
                self.add_error("other_platforms", "Please choose fewer places or shorten the extra app names.")
            else:
                cleaned["platforms"] = value
        else:
            self.add_error("platforms", "Choose at least one place to post the clip.")
        cleaned.pop("other_platforms", None)
        return cleaned


class DistributionPostForm(forms.ModelForm):
    posted_at = forms.SplitDateTimeField(widget=forms.SplitDateTimeWidget(date_attrs={"type": "date"}, time_attrs={"type": "time"}))

    class Meta:
        model = DistributionPost
        fields = ["clipper_name", "account", "platform", "post_url", "posted_at", "notes"]
        labels = {
            "clipper_name": "Who posted the clip?",
            "account": "Which account did they use?",
            "platform": "Where was it posted?",
            "post_url": "Link to the post",
            "posted_at": "When was it posted?",
            "notes": "Anything else? (optional)",
        }
        widgets = {
            "clipper_name": forms.TextInput(attrs={"placeholder": "Name or username"}),
            "account": forms.TextInput(attrs={"placeholder": "@clippername"}),
            "platform": forms.TextInput(attrs={"placeholder": "For example, TikTok"}),
            "post_url": forms.URLInput(attrs={"placeholder": "Paste the link to the post"}),
            "notes": forms.Textarea(attrs={"rows": 2, "placeholder": "Add a short note if needed"}),
        }

    def __init__(self, *args, brief, **kwargs):
        super().__init__(*args, **kwargs)
        self.brief = brief

    def clean_account(self):
        account = self.cleaned_data["account"].strip()
        allowed = {item.strip().casefold() for item in self.brief.allowed_accounts.splitlines() if item.strip()}
        if account.casefold() not in allowed:
            raise forms.ValidationError("This account is not listed in the approved distribution brief.")
        return account

    def clean_platform(self):
        platform = self.cleaned_data["platform"].strip()
        allowed = {item.strip().casefold() for item in self.brief.platforms.split(",") if item.strip()}
        if platform.casefold() not in allowed:
            raise forms.ValidationError("This platform is not listed in the approved distribution brief.")
        return platform
