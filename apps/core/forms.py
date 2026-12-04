from django import forms

from apps.processing.models import Clip
from .models import DistributionBrief, DistributionPost


class DistributionBriefForm(forms.ModelForm):
    class Meta:
        model = DistributionBrief
        fields = ["clip", "allowed_accounts", "platforms", "credit_line", "destination_url", "posting_window", "caption_rules", "editing_rules"]
        help_texts = {
            "allowed_accounts": "Enter one approved account per line, including its @handle.",
            "platforms": "Separate platforms with commas, for example TikTok, YouTube, Instagram.",
            "credit_line": "The creator credit each post must include.",
        }
        widgets = {
            "allowed_accounts": forms.Textarea(attrs={"rows": 2, "placeholder": "One account per line, including @handles"}),
            "caption_rules": forms.Textarea(attrs={"rows": 2}),
            "editing_rules": forms.Textarea(attrs={"rows": 2}),
        }

    def __init__(self, *args, creator, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["clip"].queryset = Clip.objects.filter(order__customer=creator, status__in=[Clip.Status.RENDERED, Clip.Status.APPROVED]).select_related("order")
        self.fields["clip"].label_from_instance = lambda clip: f"{clip.order.title} · {clip.title}"


class DistributionPostForm(forms.ModelForm):
    posted_at = forms.SplitDateTimeField(widget=forms.SplitDateTimeWidget(date_attrs={"type": "date"}, time_attrs={"type": "time"}))

    class Meta:
        model = DistributionPost
        fields = ["clipper_name", "account", "platform", "post_url", "posted_at", "notes"]
        widgets = {"notes": forms.Textarea(attrs={"rows": 2})}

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
