from django.db import transaction
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from account.models import UserAccount
from account.serializers import UserAccountSerializer, build_me_payload
from product.models import Product
from product.serializers import ProductSerializer
from shortlisted.pagination import StandardResultsSetPagination
from .constants import DEPOSIT, PAY, RECEIVE
from .models import Order, Transaction
from .serializers import DepositSerializer, ProductBuySerializer, UserTransactionSerializer


def get_or_create_account(user):
    account, _ = UserAccount.objects.get_or_create(
        user=user,
        defaults={'account_no': int(user.pk) + 1000},
    )
    return account


class TransactionAPIView(APIView):
    """Deposit money into the authenticated user's own account."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = DepositSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        amount = serializer.validated_data['amount']

        with transaction.atomic():
            get_or_create_account(request.user)
            account = UserAccount.objects.select_for_update().get(user=request.user)
            account.balance = account.balance + amount
            account.save(update_fields=['balance'])
            tx = Transaction.objects.create(
                account=account,
                amount=amount,
                balance_after_transaction=account.balance,
                transaction_type=DEPOSIT,
            )

        return Response(
            {
                'detail': 'Deposit successful.',
                'balance': UserAccountSerializer(account).data['balance'],
                'account': UserAccountSerializer(account).data,
                'transaction': UserTransactionSerializer(tx).data,
            },
            status=status.HTTP_201_CREATED,
        )


class ProductBuyAPIView(APIView):
    """Buy a product as the authenticated user. Buyer and seller are never trusted from the client."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ProductBuySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        product_id = serializer.validated_data['product_id']

        with transaction.atomic():
            product = (
                Product.objects.select_for_update()
                .select_related('added_by')
                .filter(pk=product_id)
                .first()
            )
            if product is None:
                return Response({'detail': 'Product does not exist.'}, status=status.HTTP_404_NOT_FOUND)
            if product.bought_by_id is not None:
                return Response({'detail': 'Product has already been bought.'}, status=status.HTTP_400_BAD_REQUEST)
            if product.added_by_id is None:
                return Response(
                    {'detail': 'This product has no seller and cannot be bought.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if product.added_by_id == request.user.id:
                return Response({'detail': 'You cannot buy your own product.'}, status=status.HTTP_400_BAD_REQUEST)

            buyer_base = get_or_create_account(request.user)
            seller_base = get_or_create_account(product.added_by)
            accounts = {
                account.pk: account
                for account in UserAccount.objects.select_for_update()
                .filter(pk__in=sorted({buyer_base.pk, seller_base.pk}))
                .order_by('pk')
            }
            buyer_account = accounts[buyer_base.pk]
            seller_account = accounts[seller_base.pk]

            price = product.price
            if buyer_account.balance < price:
                return Response({'detail': 'Insufficient balance.'}, status=status.HTTP_400_BAD_REQUEST)

            product.bought_by = request.user
            product.bought_at = timezone.now()
            product.save(update_fields=['bought_by', 'bought_at'])

            buyer_account.balance = buyer_account.balance - price
            buyer_account.save(update_fields=['balance'])
            seller_account.balance = seller_account.balance + price
            seller_account.save(update_fields=['balance'])

            Transaction.objects.create(
                account=buyer_account,
                product=product,
                amount=price,
                balance_after_transaction=buyer_account.balance,
                transaction_type=PAY,
            )
            Transaction.objects.create(
                account=seller_account,
                product=product,
                amount=price,
                balance_after_transaction=seller_account.balance,
                transaction_type=RECEIVE,
            )
            Order.objects.create(
                product=product,
                product_name=product.name,
                buyer=request.user,
                seller=product.added_by,
                price=price,
            )

        return Response(
            {
                'detail': f'You have successfully bought {product.name}.',
                'balance': UserAccountSerializer(buyer_account).data['balance'],
                'product': ProductSerializer(product).data,
                'me': build_me_payload(request.user),
            },
            status=status.HTTP_200_OK,
        )


class UserTransactionsAPIView(APIView):
    """List transactions for the authenticated user's own account."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        get_or_create_account(request.user)
        user_account = UserAccount.objects.get(user=request.user)
        transactions = Transaction.objects.filter(account=user_account).select_related('product').order_by('-timestamp', '-id')
        paginator = StandardResultsSetPagination()
        page = paginator.paginate_queryset(transactions, request)
        serializer = UserTransactionSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)
