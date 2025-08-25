from django import forms
from django.contrib.auth.forms import ReadOnlyPasswordHashField
from django.core.exceptions import ValidationError
from .models import User

class UserCreationForm(forms.ModelForm):
    """A form for creating new users in the admin interface."""
    password1 = forms.CharField(label='Password', widget=forms.PasswordInput)
    password2 = forms.CharField(label='Password confirmation', widget=forms.PasswordInput)

    class Meta:
        model = User
        fields = ('email', 'full_name', 'phone_number', 'country', 'is_agent', 'referral_code', 'profile_image')

    def clean_password2(self):
        # Check that the two password entries match
        password1 = self.cleaned_data.get("password1")
        password2 = self.cleaned_data.get("password2")
        if password1 and password2 and password1 != password2:
            raise ValidationError("Passwords don't match")
        return password2

    def save(self, commit=True):
        # Save the provided password in hashed format
        user = super().save(commit=False)
        user.set_password(self.cleaned_data["password1"])
        # Ensure username is set for AbstractUser uniqueness constraint
        if not getattr(user, 'username', None):
            user.username = user.email
        # Optionally set referral code when creating from admin
        if 'referral_code' in self.cleaned_data and self.cleaned_data.get('referral_code'):
            user.referral_code = self.cleaned_data.get('referral_code')
        if commit:
            user.save()
        return user

class UserChangeForm(forms.ModelForm):
    """A form for updating users in the admin interface."""
    password = ReadOnlyPasswordHashField(
        label="Password",
        help_text=(
            "Raw passwords are not stored, so there is no way to see this "
            "user's password, but you can change the password using "
            "<a href=\"../password/\">this form</a>."
        ),
    )

    class Meta:
        model = User
        fields = (
            'email', 'password', 'full_name', 'phone_number', 'country', 'profile_image',
            'is_active', 'is_staff', 'is_superuser', 'is_agent', 'is_agent_active',
            'referral_code',
            'referral_link_active', 'referral_link_expires_at', 'referral_link_payment_status',
            'groups', 'user_permissions'
        )

    def clean_password(self):
        # Regardless of what the user provides, return the initial value.
        # This is done here, rather than on the field, because the
        # field does not have access to the initial value
        return self.initial.get('password', '')