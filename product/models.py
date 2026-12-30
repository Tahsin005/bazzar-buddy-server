from decimal import Decimal

from django.contrib.auth.models import User
from django.core.validators import MinValueValidator
from django.db import models


class Category(models.Model):
    name = models.CharField(max_length=100)
    slug = models.SlugField(max_length=199, blank=True, null=True, unique=True)

    def __str__(self):
        return f'{self.name}'


class Product(models.Model):
    name = models.CharField(max_length=100)
    image = models.URLField()
    description = models.TextField()
    price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
    )
    categories = models.ManyToManyField(Category, related_name='products')
    added_by = models.ForeignKey(
        User,
        related_name='products_added',
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
    )
    bought_by = models.ForeignKey(
        User,
        related_name='products_bought',
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
    )
    bought_at = models.DateTimeField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f'Products name : {self.name}'


class Review(models.Model):
    product = models.ForeignKey(Product, related_name='reviews', on_delete=models.CASCADE)
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    body = models.TextField()
    created_on = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['product', 'user'], name='unique_review_per_product_user'),
        ]

    def __str__(self):
        username = self.user.username if self.user else 'deleted user'
        return f'Review by : {username}'
