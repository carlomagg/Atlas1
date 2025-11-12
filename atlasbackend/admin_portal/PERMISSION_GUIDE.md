# Permission Management Guide for Admins

## Overview
This guide explains how to view and understand permissions in the Atlas admin portal. 

**IMPORTANT**: Permissions are **read-only** for admins. Only developers can create new permissions via code/migrations.

## Viewing Permissions

### Using the API
You can view all permissions through the API:

**Example Request:**
```json
GET /api/admin/permissions/
```

**Response:**
```json
[
  {
    "id": 1,
    "name": "View Dashboard",
    "codename": "admin_portal.view_dashboard",
    "category": "USER"
  },
  ...
]
```

### Using Django Admin Panel
1. Navigate to **Admin Portal > Permissions**
2. Browse the list of available permissions
3. Use search and filters to find specific permissions
4. Click on a permission to view its details

**Note**: You cannot add, edit, or delete permissions from the admin panel. These actions are restricted to developers.

## Understanding Codename Format

Permissions use a specific codename format:
```
app_name.action_resource
```

**Examples:**
- `admin_portal.create_user` - Permission to create users
- `admin_portal.view_reports` - Permission to view reports
- `admin_portal.delete_admin` - Permission to delete admins
- `admin_portal.manage_roles` - Permission to manage roles

The codename is what the system uses internally to check permissions in the code.

## Permission Categories

Choose the appropriate category for your permission:
- **USER**: User Management permissions
- **CONTENT**: Content Management permissions
- **SETTINGS**: Settings Management permissions
- **REPORTS**: Reports Management permissions
- **OTHER**: Other permissions

## Using Permissions with Roles

As an admin, you can assign existing permissions to roles:

1. Navigate to **Admin Portal > Roles**
2. Select a role or create a new one
3. In the **Permissions** section, select the permissions you want to assign
4. Save the role

Users assigned to that role will inherit all its permissions.

## Requesting New Permissions

If you need a new permission that doesn't exist:

1. **Identify the need**: Clearly define what action needs to be controlled
2. **Contact a developer**: Provide the following information:
   - Permission name (e.g., "Export User Data")
   - Description of what it allows
   - Category (USER, CONTENT, SETTINGS, REPORTS, OTHER)
   - Use case/reason for the permission

3. **Developer creates it**: The developer will add the permission via code/migration
4. **Assign to roles**: Once created, you can assign it to appropriate roles

## For Developers: Creating Permissions

Developers should create permissions using Django management commands or migrations. See the `setup_admin_permissions.py` management command for examples.

**Example:**
```python
Permission.objects.get_or_create(
    codename='admin_portal.export_data',
    defaults={
        'name': 'Export Data',
        'description': 'Can export user and system data',
        'category': 'REPORTS'
    }
)
```

## Need Help?

If you need assistance with permissions:
1. Contact your system administrator
2. Contact a developer for new permission requests
3. Refer to the main documentation
