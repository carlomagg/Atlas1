from django.core.management.base import BaseCommand
from admin_portal.models import Permission, Role
from django.db import transaction


class Command(BaseCommand):
    help = 'Set up non-admin roles with specific permissions'

    @transaction.atomic
    def handle(self, *args, **options):
        self.stdout.write('Setting up non-admin roles with specific permissions...')
        self.create_permissions()
        self.create_roles()
        self.stdout.write(self.style.SUCCESS('Successfully set up non-admin roles'))
    
    def create_permissions(self):
        """Create permissions for non-admin tasks if they don't exist yet."""
        self.stdout.write('Creating non-admin specific permissions...')
        
        permissions_data = [
            # Specialized Non-Admin Permissions
            {
                'name': 'View Reports',
                'codename': 'non_admin.view_reports',
                'description': 'Can view reports without admin status',
                'category': 'REPORTS'
            },
            {
                'name': 'Generate Reports',
                'codename': 'non_admin.generate_reports',
                'description': 'Can generate reports without admin status',
                'category': 'REPORTS'
            },
            {
                'name': 'View Dashboard',
                'codename': 'non_admin.view_dashboard',
                'description': 'Can view the dashboard without admin status',
                'category': 'DASHBOARD'
            },
            {
                'name': 'Limited User Management',
                'codename': 'non_admin.limited_user_management',
                'description': 'Can perform limited user management without admin status',
                'category': 'USER'
            },
        ]
        
        created_count = 0
        for perm_data in permissions_data:
            permission, created = Permission.objects.get_or_create(
                codename=perm_data['codename'],
                defaults={
                    'name': perm_data['name'],
                    'description': perm_data['description'],
                    'category': perm_data['category']
                }
            )
            if created:
                created_count += 1
                self.stdout.write(f'Created permission: {permission.name}')
            else:
                self.stdout.write(f'Permission already exists: {permission.name}')
        
        self.stdout.write(f'Created {created_count} new permissions')
    
    def create_roles(self):
        """Create non-admin roles with associated permissions."""
        self.stdout.write('Creating non-admin roles...')
        
        # Define roles and their permissions
        roles_data = [
            {
                'name': 'Report Viewer',
                'description': 'Can view and generate reports without admin status',
                'is_system_role': True,
                'permissions': Permission.objects.filter(codename__in=[
                    'non_admin.view_reports',
                    'non_admin.generate_reports'
                ])
            },
            {
                'name': 'Dashboard Viewer',
                'description': 'Can view the dashboard without admin status',
                'is_system_role': True,
                'permissions': Permission.objects.filter(codename__in=[
                    'non_admin.view_dashboard'
                ])
            },
            {
                'name': 'Limited Manager',
                'description': 'Can perform limited user management without admin status',
                'is_system_role': True,
                'permissions': Permission.objects.filter(codename__in=[
                    'non_admin.limited_user_management',
                    'non_admin.view_dashboard'
                ])
            },
        ]
        
        created_count = 0
        for role_data in roles_data:
            role, created = Role.objects.get_or_create(
                name=role_data['name'],
                defaults={
                    'description': role_data['description'],
                    'is_system_role': role_data['is_system_role']
                }
            )
            
            if created:
                created_count += 1
                self.stdout.write(f'Created role: {role.name}')
            else:
                self.stdout.write(f'Role already exists: {role.name}')
            
            # Assign permissions to the role
            role.permissions.set(role_data['permissions'])
        
        self.stdout.write(f'Created {created_count} new roles') 