from decimal import Decimal

from django.contrib.auth.models import User
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from product.models import Product
from .models import Order, Transaction


class TransactionApiTests(APITestCase):
    def setUp(self):
        self.alice = User.objects.create_user(username='alice', password='StrongPass123!')
        self.bob = User.objects.create_user(username='bob', password='StrongPass123!')
        self.carol = User.objects.create_user(username='carol', password='StrongPass123!')
        self.product = Product.objects.create(
            name='Camera', image='https://example.com/c.jpg', description='Nice',
            price=500, added_by=self.alice,
        )

    def auth(self, user):
        token, _ = Token.objects.get_or_create(user=user)
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')

    def test_deposit_requires_auth(self):
        response = self.client.post('/api/transaction/deposit/', {'amount': '500.00'}, format='json')
        self.assertEqual(response.status_code, 401)

    def test_deposit_credits_only_own_account_and_ignores_account_param(self):
        self.auth(self.bob)
        response = self.client.post('/api/transaction/deposit/', {
            'amount': '500.00', 'account': self.alice.account.id,
        }, format='json')
        self.assertEqual(response.status_code, 201)
        self.bob.account.refresh_from_db()
        self.alice.account.refresh_from_db()
        self.assertEqual(self.bob.account.balance, Decimal('500.00'))
        self.assertEqual(self.alice.account.balance, Decimal('0.00'))
        self.assertEqual(response.data['balance'], '500.00')

    def test_deposit_minimum_and_atomicity(self):
        self.auth(self.bob)
        response = self.client.post('/api/transaction/deposit/', {'amount': '50.00'}, format='json')
        self.assertEqual(response.status_code, 400)
        self.bob.account.refresh_from_db()
        self.assertEqual(self.bob.account.balance, Decimal('0.00'))
        self.assertEqual(Transaction.objects.count(), 0)

    def test_buy_requires_auth_and_ignores_client_buyer_seller(self):
        self.bob.account.balance = Decimal('1000.00')
        self.bob.account.save()
        self.assertEqual(self.client.post('/api/product/buy/', {'product_id': self.product.id}, format='json').status_code, 401)

        self.auth(self.carol)
        response = self.client.post('/api/product/buy/', {
            'product_id': self.product.id,
            'user_id': self.bob.id,
            'seller_id': self.carol.id,
        }, format='json')
        self.assertEqual(response.status_code, 400)  # carol has insufficient balance
        self.bob.account.refresh_from_db()
        self.assertEqual(self.bob.account.balance, Decimal('1000.00'))
        self.product.refresh_from_db()
        self.assertIsNone(self.product.bought_by)

    def test_buy_success_moves_money_and_records_order(self):
        self.bob.account.balance = Decimal('1000.00')
        self.bob.account.save()
        self.auth(self.bob)
        response = self.client.post('/api/product/buy/', {'product_id': self.product.id}, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['balance'], '500.00')

        self.bob.account.refresh_from_db()
        self.alice.account.refresh_from_db()
        self.assertEqual(self.bob.account.balance, Decimal('500.00'))
        self.assertEqual(self.alice.account.balance, Decimal('500.00'))
        self.product.refresh_from_db()
        self.assertEqual(self.product.bought_by, self.bob)
        self.assertIsNotNone(self.product.bought_at)

        order = Order.objects.get()
        self.assertEqual(order.buyer, self.bob)
        self.assertEqual(order.seller, self.alice)
        self.assertEqual(order.price, Decimal('500.00'))
        self.assertEqual(order.product, self.product)

        pay = Transaction.objects.get(transaction_type='Pay')
        receive = Transaction.objects.get(transaction_type='Receive')
        self.assertEqual(pay.account, self.bob.account)
        self.assertEqual(receive.account, self.alice.account)
        self.assertEqual(pay.product, self.product)

        # second purchase is rejected
        response = self.client.post('/api/product/buy/', {'product_id': self.product.id}, format='json')
        self.assertEqual(response.status_code, 400)

    def test_cannot_buy_own_product_or_with_insufficient_balance(self):
        self.auth(self.alice)
        response = self.client.post('/api/product/buy/', {'product_id': self.product.id}, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('own product', response.data['detail'])

        self.auth(self.bob)
        response = self.client.post('/api/product/buy/', {'product_id': self.product.id}, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data['detail'], 'Insufficient balance.')

        response = self.client.post('/api/product/buy/', {'product_id': 99999}, format='json')
        self.assertEqual(response.status_code, 404)

    def test_transactions_endpoint_only_returns_own_ledger(self):
        self.auth(self.bob)
        self.client.post('/api/transaction/deposit/', {'amount': '200.00'}, format='json')
        self.auth(self.alice)
        self.client.post('/api/transaction/deposit/', {'amount': '300.00'}, format='json')

        self.auth(self.bob)
        response = self.client.get('/api/transaction/transactions/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['amount'], '200.00')
        self.assertIn('id', response.data['results'][0])

        # old URL with a user id is gone
        self.assertEqual(self.client.get(f'/api/transaction/transactions/{self.alice.id}/').status_code, 404)
        self.client.credentials()
        self.assertEqual(self.client.get('/api/transaction/transactions/').status_code, 401)
