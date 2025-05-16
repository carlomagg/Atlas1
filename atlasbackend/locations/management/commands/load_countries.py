from django.core.management.base import BaseCommand
from django.db import transaction
from django_countries import countries
from locations.models import Country
import requests


class Command(BaseCommand):
    help = 'Loads countries into the database from django-countries package'
    
    def handle(self, *args, **options):
        # Get country flags from restcountries.com
        try:
            response = requests.get('https://restcountries.com/v3.1/all')
            country_data = response.json()
            # Create a dictionary for easy lookup
            country_info = {}
            for country in country_data:
                code = country.get('cca2', '')
                if code:
                    country_info[code] = {
                        'flag': country.get('flags', {}).get('svg', ''),
                        'phone_code': country.get('idd', {}).get('root', '') + (country.get('idd', {}).get('suffixes', [''])[0] if country.get('idd', {}).get('suffixes') else '')
                    }
        except Exception as e:
            self.stdout.write(self.style.WARNING(f'Could not fetch country data from REST API: {e}'))
            country_info = {}
        
        # Now load from django_countries
        countries_created = 0
        
        with transaction.atomic():
            for code, name in list(countries):
                # Skip countries that already exist
                if Country.objects.filter(code=code).exists():
                    continue
                    
                info = country_info.get(code, {})
                
                country = Country.objects.create(
                    code=code,
                    name=name,
                    flag=info.get('flag', ''),
                    phone_code=info.get('phone_code', ''),
                )
                countries_created += 1
                
            self.stdout.write(self.style.SUCCESS(f'Created {countries_created} countries')) 