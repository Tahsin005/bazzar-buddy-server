from django.contrib.auth.models import User
from django.db import models

from account.models import UserAccount
from product.models import Product
from .constants import TRANSACTION_TYPE


class Transaction(models.Model):
    account = models.ForeignKey(UserAccount, related_name='transactions', on_delete=models.CASCADE)
    product = models.ForeignKey(
        Product,
        related_name='transactions',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    balance_after_transaction = models.DecimalField(max_digits=12, decimal_places=2)
    transaction_type = models.CharField(choices=TRANSACTION_TYPE, max_length=100)
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-timestamp', '-id']


class Order(models.Model):
    """Durable record of a purchase, independent of products/users being deleted."""

    product = models.ForeignKey(
        Product,
        related_name='orders',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    product_name = models.CharField(max_length=100)
    buyer = models.ForeignKey(
        User,
        related_name='orders',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    seller = models.ForeignKey(
        User,
        related_name='sales',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    price = models.DecimalField(max_digits=12, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at', '-id']

    def __str__(self):
        return f'{self.product_name} bought by {self.buyer_id} for {self.price}'
