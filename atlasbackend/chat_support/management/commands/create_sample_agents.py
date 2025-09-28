from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from chat_support.models import ChatAgent

User = get_user_model()


class Command(BaseCommand):
    help = 'Create sample chat agents for testing'

    def handle(self, *args, **options):
        self.stdout.write('Creating sample chat agents...')
        
        # Sample agent data
        agents_data = [
            {
                'email': 'support@atlas.com',
                'name': 'Sarah Johnson',
                'department': 'general',
                'company_name': 'Atlas Support Team'
            },
            {
                'email': 'tech@atlas.com', 
                'name': 'Mike Chen',
                'department': 'technical',
                'company_name': 'Atlas Technical Team'
            },
            {
                'email': 'billing@atlas.com',
                'name': 'Lisa Rodriguez', 
                'department': 'billing',
                'company_name': 'Atlas Billing Team'
            }
        ]
        
        created_count = 0
        
        for agent_data in agents_data:
            # Create or get user
            user, user_created = User.objects.get_or_create(
                email=agent_data['email'],
                defaults={
                    'first_name': agent_data['name'].split()[0],
                    'last_name': ' '.join(agent_data['name'].split()[1:]),
                    'company_name': agent_data['company_name'],
                    'is_staff': True,  # Make them staff so they can access admin
                }
            )
            
            # Create agent profile
            agent, agent_created = ChatAgent.objects.get_or_create(
                user=user,
                defaults={
                    'agent_name': agent_data['name'],
                    'agent_email': agent_data['email'],
                    'department': agent_data['department'],
                    'status': 'online',
                    'is_active': True,
                    'max_concurrent_chats': 5
                }
            )
            
            if agent_created:
                created_count += 1
                self.stdout.write(
                    self.style.SUCCESS(f'Created agent: {agent.agent_name} ({agent.department})')
                )
            else:
                self.stdout.write(
                    self.style.WARNING(f'Agent already exists: {agent.agent_name}')
                )
        
        self.stdout.write(
            self.style.SUCCESS(f'Successfully created {created_count} new agents!')
        )
        
        if created_count > 0:
            self.stdout.write('\nAgent login credentials:')
            for agent_data in agents_data:
                self.stdout.write(f'Email: {agent_data["email"]} | Password: (set via admin or createsuperuser)')
        
        self.stdout.write('\nNow agents can:')
        self.stdout.write('1. Login to Django admin at /admin/')
        self.stdout.write('2. Go to Chat Support > Chat Conversations')
        self.stdout.write('3. Click "Reply" button next to any conversation')
        self.stdout.write('4. Type and send replies easily!')
