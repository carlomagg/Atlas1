from django.db import models
from django_countries.fields import CountryField


class Country(models.Model):
    """Model for countries, using django-countries package for standardized country data."""
    code = models.CharField(max_length=2, primary_key=True)
    name = models.CharField(max_length=100)
    phone_code = models.CharField(max_length=10, blank=True, null=True)
    flag = models.CharField(max_length=255, blank=True, null=True)  # URL to flag image
    is_active = models.BooleanField(default=True)
    
    class Meta:
        verbose_name_plural = 'Countries'
        ordering = ['name']
    
    def __str__(self):
        return self.name


class State(models.Model):
    """Model for states/regions within a country."""
    name = models.CharField(max_length=100)
    country = models.ForeignKey(Country, on_delete=models.CASCADE, related_name='states')
    code = models.CharField(max_length=10, blank=True, null=True)  # State code/abbreviation
    is_active = models.BooleanField(default=True)
    
    class Meta:
        ordering = ['name']
        unique_together = ['country', 'name']
    
    def __str__(self):
        return f"{self.name}, {self.country.name}"


class LocalGovernment(models.Model):
    """Model for local government areas within a state."""
    name = models.CharField(max_length=100)
    state = models.ForeignKey(State, on_delete=models.CASCADE, related_name='local_governments')
    code = models.CharField(max_length=10, blank=True, null=True)
    is_active = models.BooleanField(default=True)
    
    class Meta:
        ordering = ['name']
        unique_together = ['state', 'name']
        verbose_name = 'Local Government'
        verbose_name_plural = 'Local Governments'
    
    def __str__(self):
        return f"{self.name}, {self.state.name}"
