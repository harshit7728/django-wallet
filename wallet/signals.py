
from django.db.models.signals import post_save
from django.dispatch import receiver

from accounts.models import User
from wallet.models import Wallet


@receiver(post_save, sender=User)
def create_user_wallet(sender, instance, created, **kwargs):

    if created and instance.role == User.Role.USER:
        Wallet.objects.get_or_create(user=instance)
