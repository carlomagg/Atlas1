from django.core.management.base import BaseCommand
from django.conf import settings


class Command(BaseCommand):
    help = 'Check WebSocket configuration and diagnose issues'

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS('🔍 Checking WebSocket Configuration...'))
        
        # Check ASGI application
        asgi_app = getattr(settings, 'ASGI_APPLICATION', None)
        if asgi_app:
            self.stdout.write(f'✅ ASGI_APPLICATION: {asgi_app}')
        else:
            self.stdout.write(self.style.ERROR('❌ ASGI_APPLICATION not configured'))
        
        # Check Channels in INSTALLED_APPS
        if 'channels' in settings.INSTALLED_APPS:
            self.stdout.write('✅ Channels is installed')
        else:
            self.stdout.write(self.style.ERROR('❌ Channels not in INSTALLED_APPS'))
        
        # Check Channel Layers
        channel_layers = getattr(settings, 'CHANNEL_LAYERS', None)
        if channel_layers:
            backend = channel_layers['default']['BACKEND']
            self.stdout.write(f'✅ Channel Layer Backend: {backend}')
            
            if 'Redis' in backend:
                self.stdout.write('📡 Using Redis for WebSocket (recommended)')
                try:
                    import redis
                    r = redis.Redis(host='127.0.0.1', port=6379, db=0)
                    r.ping()
                    self.stdout.write('✅ Redis connection successful')
                except Exception as e:
                    self.stdout.write(self.style.WARNING(f'⚠️  Redis connection failed: {e}'))
                    self.stdout.write('   Falling back to InMemory layer')
            else:
                self.stdout.write('⚠️  Using InMemory layer (not recommended for production)')
        else:
            self.stdout.write(self.style.ERROR('❌ CHANNEL_LAYERS not configured'))
        
        # Check chat_support app
        if 'chat_support' in settings.INSTALLED_APPS:
            self.stdout.write('✅ chat_support app is installed')
        else:
            self.stdout.write(self.style.ERROR('❌ chat_support app not in INSTALLED_APPS'))
        
        self.stdout.write('\n📋 WebSocket URLs:')
        self.stdout.write('   Chat: ws://localhost:8000/ws/chat/<conversation_id>/')
        self.stdout.write('   Agents: ws://localhost:8000/ws/agents/')
        
        self.stdout.write('\n🔧 To fix WebSocket issues:')
        self.stdout.write('1. Make sure you\'re running with: python manage.py runserver')
        self.stdout.write('2. Check browser console for WebSocket errors')
        self.stdout.write('3. Verify frontend is connecting to correct WebSocket URLs')
        self.stdout.write('4. Install Redis for better WebSocket performance: pip install redis')
        
        self.stdout.write('\n💡 Common issues:')
        self.stdout.write('- Frontend connecting to wrong WebSocket URL')
        self.stdout.write('- CORS issues with WebSocket connections')
        self.stdout.write('- Browser blocking WebSocket connections')
        self.stdout.write('- Server not running in ASGI mode')
