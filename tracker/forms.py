from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User

from .models import MilkEntry, UserMilkSettings


class RegisterForm(UserCreationForm):
    email = forms.EmailField(
        required=True,
        help_text='Required for password recovery (Forgot Password).',
    )
    first_name = forms.CharField(max_length=50, required=False, label='Full Name')

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ('username', 'first_name', 'email', 'password1', 'password2')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault('class', 'form-control')

    def clean_username(self):
        username = super().clean_username()
        if username:
            username = username.strip()
            if User.objects.filter(username__iexact=username).exists():
                raise forms.ValidationError('A user with that username already exists.')
        return username

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('An account with this email address already exists.')
        return email


class MilkEntryForm(forms.ModelForm):
    class Meta:
        model = MilkEntry
        fields = ['date', 'session', 'milk_type', 'quantity_liters', 'rate_per_liter', 'total_amount', 'is_paid', 'notes']
        widgets = {
            'date': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'session': forms.Select(attrs={'class': 'form-select'}),
            'milk_type': forms.Select(attrs={'class': 'form-select'}),
            'quantity_liters': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.25', 'min': '0.01'}),
            'rate_per_liter': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.50', 'min': '0'}),
            'total_amount': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'min': '0'}),
            'is_paid': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'notes': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Optional note (e.g. extra milk for tea)'}),
        }


class UserMilkSettingsForm(forms.ModelForm):
    class Meta:
        model = UserMilkSettings
        fields = [
            'currency_symbol',
            'default_milk_type',
            'default_quantity',
            'default_rate',
            'monthly_budget',
            'vendor_name',
            'vendor_phone',
        ]
        widgets = {
            'currency_symbol': forms.TextInput(attrs={'class': 'form-control', 'maxlength': '8'}),
            'default_milk_type': forms.Select(attrs={'class': 'form-select'}),
            'default_quantity': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.25', 'min': '0.01'}),
            'default_rate': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.50', 'min': '0'}),
            'monthly_budget': forms.NumberInput(attrs={'class': 'form-control', 'step': '10', 'min': '0', 'placeholder': 'Optional monthly budget'}),
            'vendor_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Ramesh Dairy'}),
            'vendor_phone': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. 919876543210 (digits only with country code)'}),
        }
