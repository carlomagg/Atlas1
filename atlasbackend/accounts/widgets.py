from django.forms.widgets import ClearableFileInput

# This is a simple extension of the ClearableFileInput widget
# We're using Django's default functionality, but just setting acceptable file types
class CustomFileInput(ClearableFileInput):
    """
    Simple customization of the file input widget to accept only specific file types.
    """
    def __init__(self, attrs=None):
        if attrs is None:
            attrs = {}
        attrs['accept'] = 'application/pdf,image/jpeg,image/png,image/jpg'
        super().__init__(attrs=attrs) 