from django.contrib import admin

from .models import Order, Transaction


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = ['id', 'account', 'amount', 'balance_after_transaction', 'transaction_type', 'product', 'timestamp']


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ['id', 'product_name', 'buyer', 'seller', 'price', 'created_at']
