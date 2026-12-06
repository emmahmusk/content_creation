from django import forms

from .models import BrandBrief, CreatorProfile, Industry


class InterestField(forms.MultipleChoiceField):
    def __init__(self, **kwargs):
        super().__init__(choices=Industry.choices, widget=forms.CheckboxSelectMultiple, **kwargs)


class CreatorProfileForm(forms.ModelForm):
    interests = InterestField(label="Your content interests")
    consent = forms.BooleanField(label="I want Kraftaa to consider my profile for relevant brand introductions and contact me about suitable briefs.")

    class Meta:
        model = CreatorProfile
        fields = ("display_name", "portfolio_url", "interests", "audience", "about", "accepting_briefs")
        labels = {"portfolio_url": "Portfolio or creator profile URL", "audience": "Tell us about your audience", "about": "What do you create?"}
        widgets = {"about": forms.Textarea(attrs={"rows": 4})}


class BrandBriefForm(forms.ModelForm):
    request_key = forms.UUIDField(widget=forms.HiddenInput)
    interests = InterestField(label="Brand interests / categories")
    consent = forms.BooleanField(label="Kraftaa may contact me about this brief and use these details to assess suitable creator matches.")
    website_confirmation = forms.CharField(required=False, label="Leave this field empty", widget=forms.HiddenInput)

    class Meta:
        model = BrandBrief
        fields = ("brand_name", "contact_name", "email", "interests", "objective", "audience", "budget", "talent", "requested_talent")
        labels = {"objective": "What should the campaign achieve?", "audience": "Who would you like to reach?",
                  "budget": "Indicative budget (include currency)", "talent": "Creator preference", "requested_talent": "Any particular creator or celebrity? (optional)"}
        widgets = {"objective": forms.Textarea(attrs={"rows": 4}), "budget": forms.TextInput(attrs={"placeholder": "For example: NGN 500,000, or discuss with our team"})}
