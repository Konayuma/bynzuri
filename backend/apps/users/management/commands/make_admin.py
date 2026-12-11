from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

User = get_user_model()


class Command(BaseCommand):
    help = 'Create or promote a user account to full By Nzuri administrator.'

    def add_arguments(self, parser):
        parser.add_argument('email', type=str, help='Email address to grant admin access.')
        parser.add_argument(
            '--password',
            type=str,
            default='',
            help='Optional password to set (leaves existing password unchanged if omitted).',
        )

    def handle(self, *args, **options):
        email = options['email'].strip().lower()
        if not email or '@' not in email:
            raise CommandError('Provide a valid email address.')

        password = options['password']
        user = User.objects.filter(email__iexact=email).first()
        created = False

        if user is None:
            user = User(
                username=email,
                email=email,
                role='admin',
                is_staff=True,
                is_superuser=True,
                is_active=True,
                email_verified=True,
            )
            if password:
                user.set_password(password)
            else:
                user.set_unusable_password()
            user.save()
            created = True
        else:
            user.role = 'admin'
            user.is_staff = True
            user.is_superuser = True
            user.is_active = True
            user.email_verified = True
            if password:
                user.set_password(password)
            user.save()

        action = 'Created and promoted' if created else 'Promoted'
        self.stdout.write(self.style.SUCCESS(f'{action} {user.email} as admin (is_staff=True, is_superuser=True).'))
