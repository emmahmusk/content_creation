from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.models import User
from django.forms import BaseFormSet, formset_factory
from .models import CustomerProfile, SocialHandle

MAX_REGISTRATION_SOCIAL_PROFILES = len(SocialHandle.Platform.choices)


class RegistrationSocialHandleForm(forms.Form):
    platform = forms.ChoiceField(
        choices=[("", "Choose a platform"), *SocialHandle.Platform.choices],
        label="Platform",
        required=False,
    )
    handle = forms.CharField(
        max_length=160,
        label="Handle or profile URL",
        required=False,
        widget=forms.TextInput(attrs={"placeholder": "@yourhandle"}),
    )

    def clean_handle(self):
        return self.cleaned_data["handle"].strip()


class BaseRegistrationSocialHandleFormSet(BaseFormSet):
    def clean(self):
        super().clean()
        if any(self.errors):
            return
        seen = set()
        for form in self.forms:
            if self.can_delete and self._should_delete_form(form):
                continue
            platform = form.cleaned_data.get("platform")
            handle = form.cleaned_data.get("handle", "").strip()
            if not platform and not handle:
                continue
            if platform and not handle:
                form.add_error("handle", "Add the matching username or profile link.")
                continue
            if handle and not platform:
                form.add_error("platform", "Choose the platform for this profile.")
                continue
            if platform in seen:
                form.add_error("platform", "Choose each social platform only once.")
            seen.add(platform)


RegistrationSocialHandleFormSet = formset_factory(
    RegistrationSocialHandleForm,
    formset=BaseRegistrationSocialHandleFormSet,
    extra=1,
    can_delete=True,
    max_num=MAX_REGISTRATION_SOCIAL_PROFILES,
    validate_max=True,
)

class RegistrationForm(UserCreationForm):
    email = forms.EmailField(widget=forms.EmailInput(attrs={"autocomplete": "email", "placeholder": "you@example.com"}))
    referral_code = forms.CharField(max_length=32, required=False, label="Referral code (optional)",
        widget=forms.TextInput(attrs={"autocomplete": "off", "placeholder": "An invitation from a Kraftaa partner"}))
    organization = forms.CharField(max_length=160, required=False, widget=forms.TextInput(attrs={"autocomplete": "organization", "placeholder": "Studio or brand name (optional)"}))
    audience_type = forms.ChoiceField(choices=CustomerProfile.Audience.choices)
    class Meta:
        model = User
        fields = ("username", "email", "organization", "audience_type", "password1", "password2")
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.label_suffix = ""
        self.fields["username"].widget.attrs.update({"autocomplete": "username", "placeholder": "Choose a username"})
        self.fields["organization"].label = "Organization (optional)"
        self.fields["audience_type"].label = "Which option best describes your work?"
        self.fields["audience_type"].choices = [("", "Choose what fits you"), *CustomerProfile.Audience.choices]
    def save(self, commit=True):
        user = super().save(commit)
        if commit:
            user.email = self.cleaned_data["email"]
            user.save(update_fields=["email"])
            profile = user.customer_profile
            profile.organization = self.cleaned_data["organization"]
            profile.audience_type = self.cleaned_data["audience_type"]
            profile.save()
        return user

    def clean_referral_code(self):
        from apps.referrals.services import active_partner
        code = self.cleaned_data.get("referral_code", "").strip().lower()
        if code:
            partner = active_partner(code)
            if not partner:
                raise forms.ValidationError("This referral code is unavailable. Remove it to continue without a referral.")
            email = self.cleaned_data.get("email", "")
            if email and (email.casefold() == partner.user.email.casefold() or User.objects.filter(email__iexact=email).exists()):
                raise forms.ValidationError("Referral rewards apply to new creators using their own email address. Remove this code or use your own new account email.")
        return code

class WorkspaceAuthenticationForm(AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.label_suffix = ""
