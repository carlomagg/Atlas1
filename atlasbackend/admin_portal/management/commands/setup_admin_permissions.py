from django.core.management.base import BaseCommand
from django.db import transaction
from admin_portal.models import Permission, Role
from django.contrib.auth import get_user_model

User = get_user_model()

class Command(BaseCommand):
    help = 'Set up initial permissions and roles for the admin portal'

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS('Starting setup of admin permissions and roles...'))
        
        try:
            with transaction.atomic():
                self.create_permissions()
                self.create_roles()
                self.setup_superuser()
                
            self.stdout.write(self.style.SUCCESS('Successfully set up admin permissions and roles'))
            
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'Error setting up admin permissions and roles: {e}'))
    
    def create_permissions(self):
        """Create all necessary permissions for the admin portal."""
        self.stdout.write('Creating permissions...')
        
        permissions_data = [
            # User Management
            {
                'name': 'View Users',
                'codename': 'admin_portal.view_user',
                'description': 'Can view user details',
                'category': 'USER'
            },
            {
                'name': 'Create User',
                'codename': 'admin_portal.create_user',
                'description': 'Can create new users',
                'category': 'USER'
            },
            {
                'name': 'Edit User',
                'codename': 'admin_portal.edit_user',
                'description': 'Can edit existing users',
                'category': 'USER'
            },
            {
                'name': 'Delete User',
                'codename': 'admin_portal.delete_user',
                'description': 'Can delete users',
                'category': 'USER'
            },
            
            # Admin Management
            {
                'name': 'Create Admin',
                'codename': 'admin_portal.create_admin',
                'description': 'Can create new admin users',
                'category': 'USER'
            },
            {
                'name': 'Promote to Admin',
                'codename': 'admin_portal.promote_to_admin',
                'description': 'Can promote regular users to admin status',
                'category': 'USER'
            },
            {
                'name': 'Delete Admin',
                'codename': 'admin_portal.delete_admin',
                'description': 'Can delete admin users',
                'category': 'USER'
            },
            
            # Role Management
            {
                'name': 'Manage Roles',
                'codename': 'admin_portal.manage_roles',
                'description': 'Can create, edit, and delete roles',
                'category': 'USER'
            },
            {
                'name': 'Assign Roles',
                'codename': 'admin_portal.assign_roles',
                'description': 'Can assign roles to users',
                'category': 'USER'
            },
            {
                'name': 'View Roles',
                'codename': 'admin_portal.view_roles',
                'description': 'Can view roles and their permissions',
                'category': 'USER'
            },
            
            # Permission Management
            {
                'name': 'Manage Permissions',
                'codename': 'admin_portal.manage_permissions',
                'description': 'Can create, edit, and delete permissions',
                'category': 'USER'
            },
            {
                'name': 'View Permissions',
                'codename': 'admin_portal.view_permissions',
                'description': 'Can view permissions',
                'category': 'USER'
            },
        ]
        
        for permission_data in permissions_data:
            Permission.objects.get_or_create(
                codename=permission_data['codename'],
                defaults={
                    'name': permission_data['name'],
                    'description': permission_data['description'],
                    'category': permission_data['category']
                }
            )
        
        self.stdout.write(self.style.SUCCESS(f'Created {len(permissions_data)} permissions'))
    
    def create_roles(self):
        """Create standard roles with associated permissions."""
        self.stdout.write('Creating roles...')
        
        # Define roles and their permissions
        roles_data = [
            {
                'name': 'Super Admin',
                'description': 'Has all admin permissions',
                'is_system_role': True,
                'permissions': Permission.objects.all()
            },
            {
                'name': 'User Manager',
                'description': 'Can manage regular users but not admins',
                'is_system_role': True,
                'permissions': Permission.objects.filter(codename__in=[
                    'admin_portal.view_user',
                    'admin_portal.create_user',
                    'admin_portal.edit_user',
                    'admin_portal.delete_user',
                    'admin_portal.view_roles',
                    'admin_portal.view_permissions',
                ])
            },
            {
                'name': 'Admin Manager',
                'description': 'Can manage admin users',
                'is_system_role': True,
                'permissions': Permission.objects.filter(codename__in=[
                    'admin_portal.view_user',
                    'admin_portal.create_admin',
                    'admin_portal.promote_to_admin',
                    'admin_portal.view_roles',
                    'admin_portal.assign_roles',
                    'admin_portal.view_permissions',
                ])
            },
            {
                'name': 'Role Manager',
                'description': 'Can manage roles and permissions',
                'is_system_role': True,
                'permissions': Permission.objects.filter(codename__in=[
                    'admin_portal.manage_roles',
                    'admin_portal.view_roles',
                    'admin_portal.manage_permissions',
                    'admin_portal.view_permissions',
                ])
            },
        ]
        
        for role_data in roles_data:
            role, created = Role.objects.get_or_create(
                name=role_data['name'],
                defaults={
                    'description': role_data['description'],
                    'is_system_role': role_data['is_system_role'],
                }
            )
            role.permissions.set(role_data['permissions'])
        
        self.stdout.write(self.style.SUCCESS(f'Created {len(roles_data)} roles'))
    
    def setup_superuser(self):
        """Check if a superuser exists, and if not, prompt to create one."""
        if not User.objects.filter(is_superuser=True).exists():
            self.stdout.write(
                self.style.WARNING('No superuser found. Please create one using the createsuperuser command.')
            )
        else:
            # Make sure superusers are also marked as admins
            for superuser in User.objects.filter(is_superuser=True):
                if not superuser.is_admin:
                    superuser.is_admin = True
                    superuser.save()
                    self.stdout.write(self.style.SUCCESS(f'Marked superuser {superuser.email} as admin')) 