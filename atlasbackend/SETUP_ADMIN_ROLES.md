# Admin Roles and Permissions Setup

## Problem: Empty Roles/Permissions Tables

If you can't select roles when creating a new admin, it means your roles and permissions tables are empty.

## Solution: Run the Setup Command

Run this command to populate the roles and permissions:

```bash
python manage.py setup_admin_permissions
```

This command will create:

### Permissions Created:
1. **View Users** - Can view user details
2. **Create User** - Can create new users
3. **Edit User** - Can edit existing users
4. **Delete User** - Can delete users
5. **Create Admin** - Can create new admin users
6. **Promote to Admin** - Can promote regular users to admin status
7. **Delete Admin** - Can delete admin users
8. **Manage Roles** - Can create, edit, and delete roles
9. **Assign Roles** - Can assign roles to users
10. **View Roles** - Can view roles and their permissions
11. **Manage Permissions** - Can create, edit, and delete permissions
12. **View Permissions** - Can view permissions

### Roles Created:
1. **Super Admin** - Has all admin permissions
2. **User Manager** - Can manage regular users but not admins
3. **Admin Manager** - Can manage admin users
4. **Role Manager** - Can manage roles and permissions

## Step-by-Step Instructions

1. **Open your terminal/command prompt**

2. **Navigate to your project directory:**
   ```bash
   cd c:\Users\mag46\Desktop\atlas-wd-backend\atlasbackend
   ```

3. **Run the setup command:**
   ```bash
   python manage.py setup_admin_permissions
   ```

4. **You should see output like:**
   ```
   Starting setup of admin permissions and roles...
   Creating permissions...
   Created 12 permissions
   Creating roles...
   Created 4 roles
   Successfully set up admin permissions and roles
   ```

5. **Refresh your admin page** and try creating a new admin again. You should now see roles available!

## Verify Setup

To verify the setup worked:

1. Go to Django Admin: `http://localhost:8000/admin/`
2. Click on **"Roles"** in the Admin Portal section
3. You should see 4 roles: Super Admin, User Manager, Admin Manager, Role Manager
4. Click on **"Permissions"** 
5. You should see 12 permissions

## Now You Can Register Admins!

After running the setup command:
1. Go to `http://localhost:8000/admin/`
2. Click **"Register New Admin"** button
3. Select one or more roles from the checkboxes
4. Fill in the form and submit
5. The new admin will receive an email with login details

## Troubleshooting

### If roles still don't appear:
1. Make sure you ran the command in the correct directory
2. Check for any error messages in the terminal
3. Try running: `python manage.py migrate` first, then run `setup_admin_permissions` again

### If you get "No module named" errors:
Make sure your virtual environment is activated:
```bash
# On Windows
venv\Scripts\activate

# On Mac/Linux
source venv/bin/activate
```

### To create custom roles:
1. Go to Admin → Admin Portal → Roles → Add Role
2. Give it a name and description
3. Select the permissions you want
4. Save

## Important Notes

- **Superusers** automatically have all permissions
- **System roles** (Super Admin, User Manager, etc.) cannot be deleted but can be modified
- You can create additional custom roles as needed
- Each admin must have at least one role assigned
