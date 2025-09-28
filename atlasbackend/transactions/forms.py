from django import forms
from django.forms import formset_factory
from .models import SubscriptionPackage, DailyBoosterPackage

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
    """Enhanced form for subscription package admin with individual feature fields"""
    
    # Common subscription features as individual fields
    max_listings = forms.IntegerField(
        label='Maximum Listings',
        initial=50,
        help_text='Number of products/services user can list'
    )
    featured_listings = forms.IntegerField(
        label='Featured Listings',
        initial=2,
        help_text='Number of featured listings allowed'
    )
    storage_gb = forms.IntegerField(
        label='Storage (GB)',
        initial=1,
        help_text='Storage space in gigabytes'
    )
    support_level = forms.ChoiceField(
        label='Support Level',
        choices=[
            ('email', 'Email Support'),
            ('phone', 'Phone + Email Support'),
            ('priority', 'Priority Support'),
            ('dedicated', 'Dedicated Manager')
        ],
        initial='email'
    )
    
    # Additional features
    bulk_upload = forms.BooleanField(
        label='Bulk Upload',
        required=False,
        help_text='Allow bulk product uploads'
    )
    api_access = forms.BooleanField(
        label='API Access',
        required=False,
        help_text='Access to API endpoints'
    )
    custom_branding = forms.BooleanField(
        label='Custom Branding',
        required=False,
        help_text='Custom branding options'
    )
    white_label = forms.BooleanField(
        label='White Label',
        required=False,
        help_text='White label solution'
    )
    custom_domain = forms.BooleanField(
        label='Custom Domain',
        required=False,
        help_text='Custom domain support'
    )
    sla_guarantee = forms.BooleanField(
        label='SLA Guarantee',
        required=False,
        help_text='Service Level Agreement guarantee'
    )
    
    # Advanced features
    analytics_dashboard = forms.BooleanField(
        label='Analytics Dashboard',
        required=False,
        help_text='Advanced analytics and reporting'
    )
    priority_listing = forms.BooleanField(
        label='Priority Listing',
        required=False,
        help_text='Priority in search results'
    )
    export_data = forms.BooleanField(
        label='Data Export',
        required=False,
        help_text='Export data capabilities'
    )
    
    class Meta:
        model = SubscriptionPackage
        fields = ['name', 'description', 'price', 'duration_days', 'is_active', 'paystack_plan_code']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 3}),
            'price': forms.NumberInput(attrs={'step': '0.01'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        
        # Pre-populate feature fields from existing JSON data
        if self.instance and self.instance.pk and self.instance.features:
            features = self.instance.features
            
            # Map JSON features to form fields
            if 'max_listings' in features:
                self.fields['max_listings'].initial = int(features['max_listings'].get('value', 50))
            if 'featured_listings' in features:
                self.fields['featured_listings'].initial = int(features['featured_listings'].get('value', 2))
            if 'storage_gb' in features:
                self.fields['storage_gb'].initial = int(features['storage_gb'].get('value', 1))
            if 'support_level' in features:
                self.fields['support_level'].initial = features['support_level'].get('value', 'email')
            
            # Boolean features
            self.fields['bulk_upload'].initial = features.get('bulk_upload', {}).get('value') == 'true'
            self.fields['api_access'].initial = features.get('api_access', {}).get('value') == 'true'
            self.fields['custom_branding'].initial = features.get('custom_branding', {}).get('value') == 'true'
            self.fields['white_label'].initial = features.get('white_label', {}).get('value') == 'true'
            self.fields['custom_domain'].initial = features.get('custom_domain', {}).get('value') == 'true'
            self.fields['sla_guarantee'].initial = features.get('sla_guarantee', {}).get('value') == 'true'
            self.fields['analytics_dashboard'].initial = features.get('analytics_dashboard', {}).get('value') == 'true'
            self.fields['priority_listing'].initial = features.get('priority_listing', {}).get('value') == 'true'
            self.fields['export_data'].initial = features.get('export_data', {}).get('value') == 'true'

    def save(self, commit=True):
        instance = super().save(commit=False)
        
        # Convert form fields back to JSON format for backward compatibility
        features = {
            'max_listings': {
                'description': 'Maximum number of listings allowed',
                'value': str(self.cleaned_data['max_listings'])
            },
            'featured_listings': {
                'description': 'Number of featured listings',
                'value': str(self.cleaned_data['featured_listings'])
            },
            'storage_gb': {
                'description': 'Storage space in GB',
                'value': str(self.cleaned_data['storage_gb'])
            },
            'support_level': {
                'description': 'Level of customer support',
                'value': self.cleaned_data['support_level']
            }
        }
        
        # Add boolean features if they are True
        boolean_features = [
            ('bulk_upload', 'Bulk upload capability'),
            ('api_access', 'API access'),
            ('custom_branding', 'Custom branding options'),
            ('white_label', 'White label solution'),
            ('custom_domain', 'Custom domain support'),
            ('sla_guarantee', 'SLA guarantee'),
            ('analytics_dashboard', 'Advanced analytics dashboard'),
            ('priority_listing', 'Priority in search results'),
            ('export_data', 'Data export capabilities')
        ]
        
        for field_name, description in boolean_features:
            if self.cleaned_data.get(field_name):
                features[field_name] = {
                    'description': description,
                    'value': 'true'
                }
        
        instance.features = features
        
        if commit:
            instance.save()
        return instance


class DailyBoosterPackageAdminForm(forms.ModelForm):
    """Enhanced form for daily booster package admin with individual feature fields"""
    
    # Booster-specific features
    boost_priority = forms.IntegerField(
        label='Boost Priority',
        initial=1,
        help_text='Priority level for search ranking (1-10, higher is better)'
    )
    featured_badge = forms.BooleanField(
        label='Featured Badge',
        required=False,
        help_text='Show featured badge on product'
    )
    top_search_results = forms.BooleanField(
        label='Top Search Results',
        required=False,
        help_text='Appear at top of search results'
    )
    homepage_visibility = forms.BooleanField(
        label='Homepage Visibility',
        required=False,
        help_text='Show on homepage featured section'
    )
    social_media_boost = forms.BooleanField(
        label='Social Media Boost',
        required=False,
        help_text='Enhanced social media sharing'
    )
    analytics_tracking = forms.BooleanField(
        label='Analytics Tracking',
        required=False,
        help_text='Detailed analytics for boosted period'
    )
    
    class Meta:
        model = DailyBoosterPackage
        fields = ['name', 'description', 'price', 'duration_days', 'is_active', 'paystack_plan_code']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 3}),
            'price': forms.NumberInput(attrs={'step': '0.01'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        
        # Pre-populate feature fields from existing JSON data
        if self.instance and self.instance.pk and self.instance.features:
            features = self.instance.features
            
            if 'boost_priority' in features:
                self.fields['boost_priority'].initial = int(features['boost_priority'].get('value', 1))
            
            # Boolean features
            self.fields['featured_badge'].initial = features.get('featured_badge', {}).get('value') == 'true'
            self.fields['top_search_results'].initial = features.get('top_search_results', {}).get('value') == 'true'
            self.fields['homepage_visibility'].initial = features.get('homepage_visibility', {}).get('value') == 'true'
            self.fields['social_media_boost'].initial = features.get('social_media_boost', {}).get('value') == 'true'
            self.fields['analytics_tracking'].initial = features.get('analytics_tracking', {}).get('value') == 'true'

    def save(self, commit=True):
        instance = super().save(commit=False)
        
        # Convert form fields back to JSON format for backward compatibility
        features = {
            'boost_priority': {
                'description': 'Priority level for search ranking',
                'value': str(self.cleaned_data['boost_priority'])
            }
        }
        
        # Add boolean features if they are True
        boolean_features = [
            ('featured_badge', 'Featured badge display'),
            ('top_search_results', 'Top search results placement'),
            ('homepage_visibility', 'Homepage featured section'),
            ('social_media_boost', 'Enhanced social media sharing'),
            ('analytics_tracking', 'Detailed analytics tracking')
        ]
        
        for field_name, description in boolean_features:
            if self.cleaned_data.get(field_name):
                features[field_name] = {
                    'description': description,
                    'value': 'true'
                }
        
        instance.features = features
        
        if commit:
            instance.save()
        return instance