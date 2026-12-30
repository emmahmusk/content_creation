import re
from urllib.parse import urlsplit

from django import forms
from django.core import signing
from django.forms import BaseModelFormSet, modelformset_factory

from apps.accounts.models import SocialHandle
from .models import BrandBrief, BrandTalentInterest, CreatorProfile, Industry


class InterestField(forms.MultipleChoiceField):
    def __init__(self, **kwargs):
        super().__init__(choices=Industry.choices, widget=forms.CheckboxSelectMultiple, **kwargs)


class CreatorProfileForm(forms.ModelForm):
    interests = InterestField(label="Content interests")
    consent = forms.BooleanField(label="I want Kraftaa to consider my profile for relevant brand introductions and contact me about suitable briefs.")

    class Meta:
        model = CreatorProfile
        fields = ("display_name", "portfolio_url", "interests", "audience", "about", "accepting_briefs")
        labels = {
            "display_name": "Creator name",
            "portfolio_url": "Portfolio link (optional)",
            "audience": "Who follows your work? (optional)",
            "about": "What do you create?",
            "accepting_briefs": "I’m open to relevant brand briefs",
        }
        widgets = {
            "display_name": forms.TextInput(attrs={"autocomplete": "name", "placeholder": "The name people know you by"}),
            "portfolio_url": forms.URLInput(attrs={"placeholder": "https://instagram.com/yourname", "inputmode": "url"}),
            "audience": forms.TextInput(attrs={"placeholder": "e.g. Nigerian music fans, mostly in Lagos"}),
            "about": forms.Textarea(attrs={"rows": 3, "placeholder": "A sentence or two about your content and style"}),
        }


class CreatorSocialHandleForm(forms.ModelForm):
    class Meta:
        model = SocialHandle
        fields = ("platform", "handle")
        labels = {"handle": "Handle or profile link"}
        widgets = {"handle": forms.TextInput(attrs={"placeholder": "@yourhandle or profile URL", "autocomplete": "off"})}


class BaseCreatorSocialHandleFormSet(BaseModelFormSet):
    def add_fields(self, form, index):
        super().add_fields(form, index)
        form.fields[self.model._meta.pk.name].queryset = self.get_queryset()

    def clean(self):
        super().clean()
        if any(self.errors):
            return
        seen = set()
        for form in self.forms:
            if not form.cleaned_data or form.cleaned_data.get("DELETE"):
                continue
            platform = form.cleaned_data.get("platform")
            if platform in seen:
                form.add_error("platform", "Choose each platform only once.")
            seen.add(platform)


CreatorSocialHandleFormSet = modelformset_factory(
    SocialHandle,
    form=CreatorSocialHandleForm,
    formset=BaseCreatorSocialHandleFormSet,
    extra=1,
    can_delete=True,
    max_num=len(SocialHandle.Platform.choices),
    validate_max=True,
)


class BrandBriefForm(forms.ModelForm):
    budget = forms.CharField(required=False, widget=forms.HiddenInput)
    AUDIENCES = [(value, label) for value, label in (
        ("gen-z", "Gen Z"), ("millennials", "Millennials"), ("parents", "Parents & families"),
        ("students", "Students"), ("professionals", "Working professionals"),
        ("entrepreneurs", "Entrepreneurs"), ("music", "Music fans"),
        ("sports", "Sports fans"), ("fashion", "Fashion & beauty"),
        ("food", "Food & lifestyle"), ("tech", "Tech enthusiasts"),
        ("local", "Local communities"))]
    audience = forms.MultipleChoiceField(choices=AUDIENCES, widget=forms.CheckboxSelectMultiple,
                                         label="Who do you want to reach?")
    budget_currency = forms.ChoiceField(choices=[("NGN", "NGN · ₦"), ("GHS", "GHS · GH₵"),
                                                 ("KES", "KES · KSh"), ("ZAR", "ZAR · R"),
                                                 ("UGX", "UGX"), ("TZS", "TZS"), ("RWF", "RWF"),
                                                 ("XOF", "XOF"), ("XAF", "XAF"), ("MAD", "MAD"),
                                                 ("EGP", "EGP"), ("ETB", "ETB"), ("USD", "USD · $"),
                                                 ("GBP", "GBP · £"), ("EUR", "EUR · €")], required=False,
                                        initial="NGN", label="Currency")
    budget_amount = forms.CharField(required=False, max_length=20, label="Budget amount",
                                    widget=forms.TextInput(attrs={"inputmode": "numeric", "placeholder": "500,000"}))
    requested_talent_id = forms.CharField(required=False, widget=forms.HiddenInput)
    request_key = forms.UUIDField(widget=forms.HiddenInput)
    fan_scout_talent = forms.CharField(required=False, max_length=160, widget=forms.HiddenInput)
    interests = InterestField(label="Brand interests / categories")
    consent = forms.BooleanField(label="Kraftaa may contact me about this brief and use these details to assess suitable creator matches.")
    website_confirmation = forms.CharField(required=False, label="Leave this field empty", widget=forms.HiddenInput)

    class Meta:
        model = BrandBrief
        fields = ("brand_name", "contact_name", "email", "interests", "objective", "audience", "budget", "talent", "requested_talent", "sprint_requested", "fan_scout_talent")
        labels = {"objective": "What should this campaign achieve?",
                  "talent": "Creator preference", "requested_talent": "Creator or celebrity in mind? (optional)",
                  "sprint_requested": "I’m interested in the ₦50,000 Match Sprint. Confirm scope and payment with me by email."}
        widgets = {"objective": forms.Textarea(attrs={"rows": 4}),
                   "requested_talent": forms.TextInput(attrs={"autocomplete": "off", "placeholder": "Search a name on Wikidata"})}

    def clean_audience(self):
        return ", ".join(dict(self.AUDIENCES)[value] for value in self.cleaned_data["audience"])

    def clean(self):
        cleaned = super().clean()
        amount = (cleaned.get("budget_amount") or "").replace(",", "").strip()
        if amount:
            if not re.fullmatch(r"[0-9]{1,12}", amount):
                self.add_error("budget_amount", "Enter digits only.")
            else:
                cleaned["budget"] = f'{cleaned.get("budget_currency") or "NGN"} {int(amount):,}'
        else:
            cleaned["budget"] = ""
        qid = (cleaned.get("requested_talent_id") or "").strip()
        name = (cleaned.get("requested_talent") or "").strip()
        if name and not re.fullmatch(r"Q[1-9][0-9]*", qid):
            self.add_error("requested_talent", "Choose a name from the search results.")
        elif name:
            cleaned["requested_talent"] = f"{name} (Wikidata {qid})"[:200]
        return cleaned


class BrandTalentInterestForm(forms.ModelForm):
    consent = forms.BooleanField(label="Kraftaa may contact me about this talent interest and use these details to assess a possible fit.")
    talent_key = forms.CharField(widget=forms.HiddenInput, max_length=80)
    talent_name = forms.CharField(widget=forms.HiddenInput, max_length=160)
    talent_category = forms.CharField(widget=forms.HiddenInput, max_length=100, required=False)
    source_url = forms.URLField(widget=forms.HiddenInput, max_length=1000, required=False)
    talent_image_url = forms.URLField(widget=forms.HiddenInput, max_length=1000, required=False)
    talent_image_source_url = forms.URLField(widget=forms.HiddenInput, max_length=1000, required=False)
    talent_image_credit = forms.CharField(widget=forms.HiddenInput, max_length=240, required=False)
    talent_image_license = forms.CharField(widget=forms.HiddenInput, max_length=80, required=False)

    class Meta:
        model = BrandTalentInterest
        fields = ("brand_name", "contact_email", "talent_key", "talent_name", "talent_category", "source_url",
                  "talent_image_url", "talent_image_source_url", "talent_image_credit", "talent_image_license")
        labels = {"brand_name": "Brand or organization", "contact_email": "Business email or best contact email"}
        widgets = {"brand_name": forms.TextInput(attrs={"autocomplete": "organization", "maxlength": 160}),
                   "contact_email": forms.EmailInput(attrs={"autocomplete": "email", "maxlength": 254, "placeholder": "you@company.com"})}

    def clean_talent_key(self):
        value = self.cleaned_data["talent_key"].strip()
        if not re.fullmatch(r"(?:wikidata:Q[1-9]\d*|roster:[1-9]\d*)", value):
            raise forms.ValidationError("Choose a person or brand from the directory.")
        return value

    def clean_source_url(self):
        value = self.cleaned_data.get("source_url", "").strip()
        if not value:
            return value
        parsed = urlsplit(value)
        if parsed.scheme == "http" and parsed.hostname == "www.wikidata.org" and re.fullmatch(r"/entity/Q[1-9]\d*", parsed.path):
            return f"https://www.wikidata.org/wiki/{parsed.path.rsplit('/', 1)[-1]}"
        if parsed.scheme != "https":
            raise forms.ValidationError("Use a secure HTTPS profile link.")
        return value

    def clean_talent_image_url(self):
        value = self.cleaned_data.get("talent_image_url", "").strip()
        if not value:
            return value
        parsed = urlsplit(value)
        try:
            valid_port = parsed.port in (None, 443)
        except ValueError:
            valid_port = False
        if (parsed.scheme != "https" or parsed.hostname not in {"upload.wikimedia.org", "thumb.wikimedia.org"}
                or parsed.username or parsed.password or not valid_port
                or not parsed.path.startswith("/wikipedia/commons/")):
            raise forms.ValidationError("Choose an image served from Wikimedia Commons.")
        if not self.cleaned_data.get("talent_key", "").startswith("wikidata:"):
            raise forms.ValidationError("This image is not linked to a Wikidata record.")
        return value

    def clean_talent_image_source_url(self):
        value = self.cleaned_data.get("talent_image_source_url", "").strip()
        if not value:
            return value
        parsed = urlsplit(value)
        try:
            valid_port = parsed.port in (None, 443)
        except ValueError:
            valid_port = False
        if (parsed.scheme != "https" or parsed.hostname != "commons.wikimedia.org"
                or parsed.username or parsed.password or not valid_port or not parsed.path.startswith("/wiki/File:")):
            raise forms.ValidationError("Use the Wikimedia Commons file page as the image source.")
        return value


from .models import CollaborationIdea
from .idea_reasons import REASON_CHOICES, REASON_LABELS


class CollaborationIdeaForm(forms.ModelForm):
    first_source = forms.ChoiceField(choices=(("", "Wikidata (default)"), ("spotify", "Spotify"), ("apple", "Apple Music"), ("youtube", "YouTube")), required=False)
    second_source = forms.ChoiceField(choices=(("", "Wikidata (default)"), ("spotify", "Spotify"), ("apple", "Apple Music"), ("youtube", "YouTube")), required=False)
    show_source = forms.ChoiceField(choices=(("", "Wikidata (default)"), ("apple", "Apple Podcasts"), ("spotify", "Spotify"), ("youtube", "YouTube"), ("twitch", "Twitch")), required=False)
    request_key = forms.UUIDField(widget=forms.HiddenInput)
    website_confirmation = forms.CharField(required=False, widget=forms.HiddenInput)
    first_profession_token = forms.CharField(required=False, widget=forms.HiddenInput)
    second_profession_token = forms.CharField(required=False, widget=forms.HiddenInput)
    first_portrait_token = forms.CharField(required=False, widget=forms.HiddenInput)
    second_portrait_token = forms.CharField(required=False, widget=forms.HiddenInput)
    consent = forms.BooleanField(label="Kraftaa may review my suggestion and contact me at this email about it.")
    share_publicly = forms.BooleanField(required=False, label="Show this pairing and its support count on the public board now. Show my custom debate topic and written idea after review. My name and email stay private.")
    reasons = forms.MultipleChoiceField(choices=REASON_CHOICES, required=False)
    idea = forms.CharField(required=False, max_length=3000, widget=forms.Textarea(attrs={"rows": 2, "placeholder": "Add your own angle…"}))

    class Meta:
        model = CollaborationIdea
        fields = ("kind", "first_name", "first_wikidata_id", "first_source", "first_youtube_channel_id", "second_name", "second_wikidata_id", "second_source", "second_youtube_channel_id", "show_directory_id", "show_source", "is_twitch_stream", "twitch_channel_id", "is_youtube_show", "youtube_channel_id", "debate_platform", "debate_platform_directory_id", "debate_platform_wikidata_id", "debate_topic", "idea", "contact_name", "email", "share_publicly")
        labels = {"kind": "What would you love to see?", "first_name": "First artist or brand", "second_name": "Second artist, celebrity or creator", "idea": "Why would they be a great match?", "contact_name": "Your name", "email": "An email where we can reach you"}
        widgets = {
            "first_name": forms.TextInput(attrs={"placeholder": "Search or enter a name"}),
            "second_name": forms.TextInput(attrs={"placeholder": "Search or enter a name"}),
            "first_wikidata_id": forms.HiddenInput,
            "first_youtube_channel_id": forms.HiddenInput,
            "second_wikidata_id": forms.HiddenInput,
            "second_youtube_channel_id": forms.HiddenInput,
            "show_directory_id": forms.HiddenInput,
            "is_twitch_stream": forms.CheckboxInput,
            "twitch_channel_id": forms.HiddenInput,
            "is_youtube_show": forms.HiddenInput,
            "youtube_channel_id": forms.HiddenInput,
            "debate_platform": forms.TextInput(attrs={"placeholder": "Search show, event or venue", "autocomplete": "off"}),
            "debate_platform_directory_id": forms.HiddenInput,
            "debate_platform_wikidata_id": forms.HiddenInput,
            "debate_topic": forms.TextInput(attrs={"placeholder": "Choose a theme or write a topic", "maxlength": "180", "autocomplete": "off"}),
        }

    def clean(self):
        data = super().clean()
        for side in ("first", "second"):
            profession = ""
            token = data.get(f"{side}_profession_token") or ""
            qid = data.get(f"{side}_wikidata_id") or ""
            name = " ".join((data.get(f"{side}_name") or "").split())
            if token and qid and name:
                try:
                    source = signing.loads(token, salt="hub-collaboration-profession", max_age=86400)
                    if source.get("id") == qid and source.get("name", "").casefold() == name.casefold():
                        profession = str(source.get("profession") or "")[:80]
                except (signing.BadSignature, TypeError, ValueError, AttributeError):
                    pass
            data[f"{side}_profession"] = profession
        if data.get("first_name", "").casefold() == data.get("second_name", "").casefold() and data.get("first_name"):
            self.add_error("second_name", "Choose a different person or brand for this pairing.")
        brand_kinds = {CollaborationIdea.Kind.BRAND, CollaborationIdea.Kind.BRANDS}
        for side in ("first", "second"):
            source_key = f"{side}_source"
            channel_key = f"{side}_youtube_channel_id"
            is_brand = (side == "first" and data.get("kind") in brand_kinds) or (side == "second" and data.get("kind") == CollaborationIdea.Kind.BRANDS)
            if side == "second" and data.get("kind") == CollaborationIdea.Kind.PODCAST:
                data[source_key] = ""
            elif is_brand and data.get(source_key) in {"spotify", "apple"}:
                self.add_error(source_key, "Choose Wikidata or YouTube for a brand.")
            if data.get(source_key) in {"spotify", "apple", "youtube"}:
                data[f"{side}_wikidata_id"] = ""
                data[f"{side}_profession"] = ""
            data[f"{side}_portrait"] = {}
            if data.get(f"{side}_portrait_token"):
                try:
                    from .collaboration_images import _trusted_image_url
                    portrait_claim = signing.loads(data[f"{side}_portrait_token"], salt="hub-collaboration-selected-image", max_age=86400)
                    portrait = portrait_claim.get("image") or {}
                    expected_source = (data.get("show_source") or "wikidata") if side == "second" and data.get("kind") == CollaborationIdea.Kind.PODCAST else (data.get(source_key) or "wikidata")
                    if (portrait_claim.get("name", "").casefold() == (data.get(f"{side}_name") or "").strip().casefold()
                            and portrait_claim.get("source") == expected_source
                            and _trusted_image_url(portrait.get("url", ""))):
                        data[f"{side}_portrait"] = portrait
                except (signing.BadSignature, TypeError, ValueError, AttributeError):
                    pass
            if data.get(source_key) != "youtube":
                data[channel_key] = ""
            elif data.get(channel_key) and not re.fullmatch(r"UC[a-zA-Z0-9_-]{22}", data[channel_key]):
                self.add_error(channel_key, "Choose a listed YouTube channel or enter its name yourself.")
        source = data.get("show_source") or ("twitch" if data.get("is_twitch_stream") else "youtube" if data.get("is_youtube_show") else "apple" if data.get("show_directory_id") else "wikidata")
        data["show_source"] = source if data.get("kind") == CollaborationIdea.Kind.PODCAST else ""
        data["is_twitch_stream"] = source == "twitch" and data.get("kind") == CollaborationIdea.Kind.PODCAST
        data["is_youtube_show"] = source == "youtube" and data.get("kind") == CollaborationIdea.Kind.PODCAST
        if data.get("kind") != CollaborationIdea.Kind.PODCAST:
            data["show_directory_id"] = ""
            data["is_twitch_stream"] = False
            data["twitch_channel_id"] = ""
            data["is_youtube_show"] = False
            data["youtube_channel_id"] = ""
        elif data.get("is_twitch_stream"):
            data["show_directory_id"] = ""
            data["youtube_channel_id"] = ""
            if data.get("twitch_channel_id") and not re.fullmatch(r"[0-9]{1,32}", data["twitch_channel_id"]):
                self.add_error("twitch_channel_id", "Choose a listed Twitch channel or enter its name yourself.")
        elif data.get("is_youtube_show"):
            data["show_directory_id"] = ""
            data["twitch_channel_id"] = ""
            if data.get("youtube_channel_id") and not re.fullmatch(r"UC[a-zA-Z0-9_-]{22}", data["youtube_channel_id"]):
                self.add_error("youtube_channel_id", "Choose a listed YouTube channel or enter its name yourself.")
        elif source in {"wikidata", "spotify"}:
            data["show_directory_id"] = ""
        elif data.get("show_directory_id") and not data["show_directory_id"].isdigit():
            self.add_error("show_directory_id", "Choose a listed show or enter its name yourself.")
        if not data.get("is_twitch_stream"):
            data["twitch_channel_id"] = ""
        if not data.get("is_youtube_show"):
            data["youtube_channel_id"] = ""
        if data.get("kind") == CollaborationIdea.Kind.DEBATE:
            topic = " ".join((data.get("debate_topic") or "").split())
            if len(topic) < 8:
                self.add_error("debate_topic", "Choose a theme or write a clear debate topic (at least 8 characters).")
            data["debate_topic"] = topic
            if not (data.get("debate_platform") or "").strip():
                self.add_error("debate_platform", "Choose where you would like this debate to happen.")
            if data.get("debate_platform_directory_id") and not data["debate_platform_directory_id"].isdigit():
                self.add_error("debate_platform_directory_id", "Choose a listed show or enter its name yourself.")
            if data.get("debate_platform_wikidata_id") and not re.fullmatch(r"Q[1-9]\d*", data["debate_platform_wikidata_id"]):
                self.add_error("debate_platform_wikidata_id", "Choose a listed event or enter its name yourself.")
            if data.get("debate_platform_directory_id") and data.get("debate_platform_wikidata_id"):
                self.add_error("debate_platform", "Choose one stage for this debate.")
        else:
            data["debate_platform"] = ""
            data["debate_platform_directory_id"] = ""
            data["debate_platform_wikidata_id"] = ""
            data["debate_topic"] = ""
        reasons = list(dict.fromkeys(data.get("reasons", [])))
        data["reasons"] = reasons
        allowed = REASON_LABELS.get(data.get("kind"), {})
        if len(reasons) > 2:
            self.add_error("reasons", "Choose up to two reasons.")
        if any(reason not in allowed for reason in reasons):
            self.add_error("reasons", "Choose reasons for the selected idea type.")
        detail = (data.get("idea") or "").strip()
        data["idea_detail"] = detail
        if not reasons and not detail:
            self.add_error("idea", "Choose a reason or add your own angle.")
        if reasons and all(reason in allowed for reason in reasons):
            summary = "; ".join(allowed[reason] for reason in reasons)
            data["idea"] = f"{summary}. {detail}" if detail else f"{summary}."
            if len(data["idea"]) > 3000:
                self.add_error("idea", "Keep your idea under 3,000 characters.")
        return data
