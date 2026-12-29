from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status

from shortlisted.pagination import StandardResultsSetPagination
from account.models import UserAccount
from .models import Transaction
from .serializers import TransactionSerializer, ProductBuySerializer, UserTransactionSerializer


class TransactionAPIView(APIView):
    def post(self, request):
        serializer = TransactionSerializer(data=request.data)
        if serializer.is_valid():
            transaction = serializer.save()
            response_data = {
                'message': 'Deposit successfull',
                'transaction_id': transaction.id,
            }
            return Response(response_data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class ProductBuyAPIView(APIView):
    def post(self, request):
        serializer = ProductBuySerializer(data=request.data)
        if serializer.is_valid():
            bought_product = serializer.save()
            return Response({'message': f'You have successfully bought the product {bought_product.name}'})
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class UserTransactionsAPIView(APIView):
    def get(self, request, user_id):
        try:
            user_account = UserAccount.objects.get(user_id=user_id)
        except UserAccount.DoesNotExist:
            return Response({'error': 'User account does not exist'}, status=status.HTTP_404_NOT_FOUND)

        transactions = Transaction.objects.filter(account=user_account).order_by('-timestamp', '-id')
        paginator = StandardResultsSetPagination()
        page = paginator.paginate_queryset(transactions, request)
        serializer = UserTransactionSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)
