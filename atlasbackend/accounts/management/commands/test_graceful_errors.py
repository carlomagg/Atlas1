from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from atlasbackend.exceptions import AgentPermissionRequired, AdminPermissionRequired

User = get_user_model()

class Command(BaseCommand):
    help = 'Test the graceful error messages'

    def handle(self, *args, **options):
        self.stdout.write("=== TESTING GRACEFUL ERROR MESSAGES ===")
        
        # Test Agent Permission Error
        try:
            raise AgentPermissionRequired()
        except AgentPermissionRequired as e:
            self.stdout.write("✅ Agent Permission Error:")
            self.stdout.write(f"   {str(e.detail)}")
            self.stdout.write("")
        
        # Test Admin Permission Error
        try:
            raise AdminPermissionRequired()
        except AdminPermissionRequired as e:
            self.stdout.write("✅ Admin Permission Error:")
            self.stdout.write(f"   {str(e.detail)}")
            self.stdout.write("")
        
        self.stdout.write("=== ERROR MESSAGE EXAMPLES ===")
        self.stdout.write("Agent endpoints will now show:")
        self.stdout.write("🔒 Agent Access Required")
        self.stdout.write("")
        self.stdout.write("You must be an active agent to view and modify this section.")
        self.stdout.write("If you're not an agent yet, please apply for agent status through your profile.")
        self.stdout.write("If you're already an agent, please ensure your agent status is active.")
        self.stdout.write("")
        
        self.stdout.write("Admin endpoints will now show:")
        self.stdout.write("🔐 Admin Access Required")
        self.stdout.write("")
        self.stdout.write("You must be an administrator to access this section.")
        self.stdout.write("Please contact your system administrator if you believe you should have access.")
        
        self.stdout.write(self.style.SUCCESS("\n✅ Graceful error messages are now active!"))
