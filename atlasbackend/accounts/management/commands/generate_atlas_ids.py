from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from accounts.utils import generate_unique_atlas_id

User = get_user_model()

class Command(BaseCommand):
    help = 'Generate unique Atlas IDs for all users that do not have one'

    def handle(self, *args, **options):
        # Get users without atlas_id
        users_without_atlas_id = User.objects.filter(atlas_id__isnull=True)
        
        if not users_without_atlas_id.exists():
            self.stdout.write(self.style.SUCCESS('All users already have Atlas IDs. Nothing to do.'))
            return
        
        total_users = users_without_atlas_id.count()
        self.stdout.write(f'Found {total_users} users without Atlas IDs. Generating...')
        
        # Generate Atlas IDs for each user
        count = 0
        for user in users_without_atlas_id:
            atlas_id = generate_unique_atlas_id(User)
            user.atlas_id = atlas_id
            user.save(update_fields=['atlas_id'])
            count += 1
            if count % 10 == 0 or count == total_users:
                self.stdout.write(f'Generated Atlas IDs for {count}/{total_users} users')
        
        self.stdout.write(self.style.SUCCESS(f'Successfully generated Atlas IDs for {count} users')) 