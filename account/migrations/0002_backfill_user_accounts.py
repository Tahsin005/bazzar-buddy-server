from django.db import migrations


def create_missing_accounts(apps, schema_editor):
    User = apps.get_model('auth', 'User')
    UserAccount = apps.get_model('account', 'UserAccount')
    for user in User.objects.filter(account__isnull=True):
        account_no = user.pk + 1000
        while UserAccount.objects.filter(account_no=account_no).exists():
            account_no += 1
        UserAccount.objects.create(user=user, account_no=account_no, balance=0)


def noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('account', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(create_missing_accounts, noop),
    ]
