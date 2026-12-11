from django.contrib.auth.hashers import make_password
from django.db import migrations

ADMIN_EMAIL = 'sepokon@gmail.com'


def promote_sepokon_admin(apps, schema_editor):
    User = apps.get_model('users', 'User')
    user = User.objects.filter(email__iexact=ADMIN_EMAIL).first()
    if user is not None:
        user.role = 'admin'
        user.is_staff = True
        user.is_superuser = True
        user.is_active = True
        user.email_verified = True
        user.save(update_fields=['role', 'is_staff', 'is_superuser', 'is_active', 'email_verified'])
    else:
        base_username = ADMIN_EMAIL
        username = base_username
        suffix = 1
        while User.objects.filter(username=username).exists():
            username = f'{base_username}_{suffix}'
            suffix += 1
        User.objects.create(
            username=username,
            email=ADMIN_EMAIL,
            password=make_password(None),
            role='admin',
            is_staff=True,
            is_superuser=True,
            is_active=True,
            email_verified=True,
        )


class Migration(migrations.Migration):
    dependencies = [
        ('users', '0004_password_reset_and_support_inquiry'),
    ]

    operations = [
        migrations.RunPython(promote_sepokon_admin, migrations.RunPython.noop),
    ]
