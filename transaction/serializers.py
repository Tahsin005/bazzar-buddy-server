from decimal import Decimal

from rest_framework import serializers

from .models import Transaction


class DepositSerializer(serializers.Serializer):
    amount = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        min_value=Decimal('100.00'),
    )


class ProductBuySerializer(serializers.Serializer):
    product_id = serializers.IntegerField()


class UserTransactionSerializer(serializers.ModelSerializer):
    product_name = serializers.SerializerMethodField()

    class Meta:
        model = Transaction
        fields = [
            'id',
            'amount',
            'balance_after_transaction',
            'transaction_type',
            'timestamp',
            'product',
            'product_name',
        ]

    def get_product_name(self, obj):
        return obj.product.name if obj.product else None
