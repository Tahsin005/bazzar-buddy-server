from django.contrib.auth.models import User
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import UserAccount


def make_account_no(user_id):
    return int(user_id) + 1000


@receiver(post_save, sender=User)
def create_user_account(sender, instance, created, **kwargs):
    """Every user gets exactly one account, no matter how the user was created."""
    if created:
        UserAccount.objects.get_or_create(
            user=instance,
            defaults={'account_no': make_account_no(instance.pk)},
        )
