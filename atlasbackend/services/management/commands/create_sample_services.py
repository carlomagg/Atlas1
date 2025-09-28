from django.core.management.base import BaseCommand
from services.models import ITService, MediaService


class Command(BaseCommand):
    help = 'Create sample IT and Media services'

    def handle(self, *args, **options):
        self.stdout.write('Creating sample services...')
        
        # Create IT Services
        it_services = [
            {
                'title': 'Website Development',
                'description': 'Custom website development using modern technologies. We create responsive, fast, and SEO-optimized websites for businesses of all sizes.',
                'price': 150000.00
            },
            {
                'title': 'Mobile App Development',
                'description': 'Native and cross-platform mobile app development for iOS and Android. From concept to deployment.',
                'price': 300000.00
            },
            {
                'title': 'IT Consultation',
                'description': 'Expert IT consultation services to help your business leverage technology effectively. Strategic planning and implementation guidance.',
                'price': None  # Contact admin
            },
            {
                'title': 'System Integration',
                'description': 'Seamless integration of various software systems and platforms to improve business efficiency and data flow.',
                'price': 200000.00
            },
            {
                'title': 'Cloud Migration Services',
                'description': 'Migrate your business to the cloud with our expert guidance. AWS, Azure, and Google Cloud Platform specialists.',
                'price': None  # Contact admin
            },
            {
                'title': 'Cybersecurity Assessment',
                'description': 'Comprehensive security audit and vulnerability assessment to protect your business from cyber threats.',
                'price': 100000.00
            }
        ]
        
        # Create Media Services
        media_services = [
            {
                'title': 'Video Production',
                'description': 'Professional video production services including corporate videos, commercials, and promotional content.',
                'price': 250000.00
            },
            {
                'title': 'Graphic Design',
                'description': 'Creative graphic design services for branding, marketing materials, and digital content.',
                'price': 75000.00
            },
            {
                'title': 'Photography Services',
                'description': 'Professional photography for events, products, corporate headshots, and marketing campaigns.',
                'price': 100000.00
            },
            {
                'title': 'Social Media Management',
                'description': 'Complete social media management including content creation, posting, and engagement strategies.',
                'price': None  # Contact admin
            },
            {
                'title': 'Content Writing',
                'description': 'Professional content writing services for websites, blogs, marketing materials, and SEO content.',
                'price': 50000.00
            },
            {
                'title': 'Brand Identity Design',
                'description': 'Complete brand identity design including logo, color schemes, typography, and brand guidelines.',
                'price': None  # Contact admin
            },
            {
                'title': 'Digital Marketing Campaign',
                'description': 'End-to-end digital marketing campaigns including strategy, content creation, and performance tracking.',
                'price': 200000.00
            }
        ]
        
        # Create IT Services
        created_it = 0
        for service_data in it_services:
            service, created = ITService.objects.get_or_create(
                title=service_data['title'],
                defaults=service_data
            )
            if created:
                created_it += 1
                self.stdout.write(f'Created IT Service: {service.title}')
            else:
                self.stdout.write(f'IT Service already exists: {service.title}')
        
        # Create Media Services
        created_media = 0
        for service_data in media_services:
            service, created = MediaService.objects.get_or_create(
                title=service_data['title'],
                defaults=service_data
            )
            if created:
                created_media += 1
                self.stdout.write(f'Created Media Service: {service.title}')
            else:
                self.stdout.write(f'Media Service already exists: {service.title}')
        
        self.stdout.write(
            self.style.SUCCESS(
                f'Successfully created {created_it} IT services and {created_media} media services!'
            )
        )
