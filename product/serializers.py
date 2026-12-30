from django.contrib.auth.models import User
from rest_framework import serializers

from .models import Category, Product, Review


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'username']


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ['id', 'name', 'slug']


class ReviewSerializer(serializers.ModelSerializer):
    product = serializers.PrimaryKeyRelatedField(queryset=Product.objects.all())
    user = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = Review
        fields = ['id', 'product', 'user', 'body', 'created_on']
        read_only_fields = ['id', 'user', 'created_on']


class ProductSerializer(serializers.ModelSerializer):
    categories = CategorySerializer(many=True, read_only=True)
    category_ids = serializers.PrimaryKeyRelatedField(
        many=True,
        write_only=True,
        required=False,
        queryset=Category.objects.all(),
        source='categories',
    )

    class Meta:
        model = Product
        fields = [
            'id',
            'name',
            'image',
            'description',
            'price',
            'added_by',
            'bought_by',
            'bought_at',
            'created_at',
            'updated_at',
            'categories',
            'category_ids',
        ]
        read_only_fields = [
            'id',
            'added_by',
            'bought_by',
            'bought_at',
            'created_at',
            'updated_at',
            'categories',
        ]

    def validate(self, attrs):
        if self.instance is None and not attrs.get('categories'):
            raise serializers.ValidationError({'category_ids': 'Select at least one category.'})
        return attrs
