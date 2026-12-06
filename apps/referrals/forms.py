from decimal import Decimal

from django import forms


class PartnerJoinForm(forms.Form):
    accept_rules = forms.BooleanField(label="I agree to the direct referral programme rules below.")


class PayoutForm(forms.Form):
    currency = forms.ChoiceField(choices=[("NGN", "NGN · Nigerian naira"), ("USD", "USD · US dollars")])
    amount = forms.DecimalField(max_digits=14, decimal_places=2, min_value=Decimal("0.01"))
    bank_name = forms.CharField(max_length=100, label="Bank name", widget=forms.TextInput(attrs={"autocomplete": "off"}))
    account_name = forms.CharField(max_length=120, label="Account holder name", widget=forms.TextInput(attrs={"autocomplete": "off"}))
    account_number = forms.RegexField(regex=r"^[0-9]{10}$", label="Account number", max_length=10,
        error_messages={"invalid": "Enter a 10-digit Nigerian bank account number."},
        widget=forms.TextInput(attrs={"inputmode": "numeric", "autocomplete": "off"}))
    confirm_account = forms.BooleanField(label="This is my bank account and it can receive the selected currency. USD requires a USD domiciliary account.")
