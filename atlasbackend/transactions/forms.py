from django import forms
from django.forms import formset_factory
from .models import SubscriptionPackage

class FeatureForm(forms.Form):
    """Form for a single feature"""
    key = forms.CharField(
        max_length=50,
        widget=forms.TextInput(attrs={
            'class': 'feature-key',
            'placeholder': 'e.g., max_invoices'
        })
    )
    name = forms.CharField(
        max_length=100,
        widget=forms.TextInput(attrs={
            'class': 'feature-name',
            'placeholder': 'e.g., Monthly Invoice Limit'
        })
    )
    value = forms.CharField(
        max_length=100,
        widget=forms.TextInput(attrs={
            'class': 'feature-value',
            'placeholder': 'e.g., 100'
        })
    )

# Create a formset for features
FeatureFormSet = formset_factory(FeatureForm, extra=3, can_delete=True)

class SubscriptionPackageAdminForm(forms.ModelForm):
    """Custom form for subscription package admin"""
    class Meta:
        model = SubscriptionPackage
        fields = ['name', 'price', 'description', 'is_active']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.features_data = []
        
        instance = kwargs.get('instance')
        if instance:
            # Pre-populate features data for existing package
            for key, data in instance.features.items():
                self.features_data.append({
                    'key': key,
                    'name': data.get('name', ''),
                    'value': data.get('value', '')
                })

    def clean(self):
        cleaned_data = super().clean()
        features = {}
        
        # Features will be processed in the admin view
        return cleaned_data

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.features = self.cleaned_data.get('features', {})
        if commit:
            instance.save()
        return instance 