from django.db import migrations


def normalize_emails(apps, schema_editor):
    """Lowercase/strip existing emails and refuse to continue on duplicates."""
    User = apps.get_model('auth', 'User')
    seen = {}
    duplicates = []
    for user in User.objects.exclude(email='').order_by('id'):
        normalized = user.email.strip().lower()
        if normalized != user.email:
            User.objects.filter(pk=user.pk).update(email=normalized)
        if normalized in seen:
            duplicates.append(f'{normalized!r} (users {seen[normalized]} and {user.pk})')
        else:
            seen[normalized] = user.pk
    if duplicates:
        raise RuntimeError(
            'Cannot add unique email index; resolve duplicate emails first: ' + ', '.join(duplicates)
        )


def noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('account', '0002_backfill_user_accounts'),
    ]

    operations = [
        migrations.RunPython(normalize_emails, noop),
        # Case-insensitive unique email over non-empty addresses. Works on SQLite
        # and PostgreSQL (the databases this project supports).
        migrations.RunSQL(
            sql=(
                "CREATE UNIQUE INDEX IF NOT EXISTS auth_user_email_ci_unique "
                "ON auth_user (LOWER(email)) WHERE email <> '';"
            ),
            reverse_sql="DROP INDEX IF EXISTS auth_user_email_ci_unique;",
        ),
    ]
