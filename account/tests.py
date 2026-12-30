from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth.models import User
from django.contrib.auth.tokens import default_token_generator
from django.core.cache import cache
from django.utils import timezone
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from .models import UserAccount


class AccountApiTests(APITestCase):
    def setUp(self):
        cache.clear()  # reset DRF throttle counters between tests
        self.user = User.objects.create_user(
            username='alice', email='alice@example.com', password='StrongPass123!'
        )
        self.other = User.objects.create_user(
            username='bob', email='bob@example.com', password='StrongPass123!'
        )

    def auth(self, user):
        token, _ = Token.objects.get_or_create(user=user)
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')
        return token

    def test_user_auto_gets_account(self):
        self.assertTrue(UserAccount.objects.filter(user=self.user).exists())
        self.assertEqual(self.user.account.account_no, self.user.id + 1000)

    @patch('account.views.send_confirmation_email')
    def test_register_creates_inactive_user_and_account(self, mock_send):
        response = self.client.post('/api/user/register/', {
            'username': 'carol',
            'first_name': 'Carol',
            'last_name': 'C',
            'email': 'Carol@Example.com',
            'password': 'StrongPass123!',
            'confirm_password': 'StrongPass123!',
        }, format='json')
        self.assertEqual(response.status_code, 201)
        user = User.objects.get(username='carol')
        self.assertFalse(user.is_active)
        self.assertTrue(UserAccount.objects.filter(user=user).exists())
        self.assertEqual(user.email, 'Carol@example.com')
        mock_send.assert_called_once()

    def test_register_rejects_weak_password_and_duplicate_email(self):
        response = self.client.post('/api/user/register/', {
            'username': 'dave', 'first_name': 'D', 'last_name': 'V',
            'email': 'dave@example.com', 'password': '123',
            'confirm_password': '123',
        }, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertFalse(User.objects.filter(username='dave').exists())

        response = self.client.post('/api/user/register/', {
            'username': 'dave', 'first_name': 'D', 'last_name': 'V',
            'email': 'ALICE@example.com', 'password': 'StrongPass123!',
            'confirm_password': 'StrongPass123!',
        }, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('email', response.data)

    @patch('account.views.send_confirmation_email', side_effect=RuntimeError('smtp down'))
    def test_failed_email_rolls_back_registration(self, mock_send):
        response = self.client.post('/api/user/register/', {
            'username': 'erin', 'first_name': 'E', 'last_name': 'R',
            'email': 'erin@example.com', 'password': 'StrongPass123!',
            'confirm_password': 'StrongPass123!',
        }, format='json')
        self.assertEqual(response.status_code, 503)
        self.assertFalse(User.objects.filter(username='erin').exists())

    def test_login_returns_token_and_own_account(self):
        response = self.client.post('/api/user/login/', {
            'username': 'alice', 'password': 'StrongPass123!',
        }, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertIn('token', response.data)
        self.assertEqual(response.data['id'], self.user.id)
        self.assertEqual(response.data['account']['id'], self.user.account.id)

    def test_login_rotates_previous_token(self):
        first = self.client.post('/api/user/login/', {
            'username': 'alice', 'password': 'StrongPass123!',
        }, format='json').data['token']
        second = self.client.post('/api/user/login/', {
            'username': 'alice', 'password': 'StrongPass123!',
        }, format='json').data['token']
        self.assertNotEqual(first, second)
        self.assertFalse(Token.objects.filter(key=first).exists())

    def test_expired_token_is_rejected_and_deleted(self):
        token = self.auth(self.user)
        Token.objects.filter(pk=token.pk).update(created=timezone.now() - timedelta(days=30))
        response = self.client.get('/api/user/me/')
        self.assertEqual(response.status_code, 401)
        self.assertIn('expired', response.data['detail'].lower())
        self.assertFalse(Token.objects.filter(pk=token.pk).exists())

    def test_v1_prefix_works(self):
        self.auth(self.user)
        response = self.client.get('/api/v1/user/me/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['username'], 'alice')

    def test_login_invalid_credentials_returns_401(self):
        response = self.client.post('/api/user/login/', {
            'username': 'alice', 'password': 'wrong',
        }, format='json')
        self.assertEqual(response.status_code, 401)

    def test_inactive_user_cannot_login(self):
        self.user.is_active = False
        self.user.save()
        response = self.client.post('/api/user/login/', {
            'username': 'alice', 'password': 'StrongPass123!',
        }, format='json')
        self.assertEqual(response.status_code, 403)

    @patch('account.views.send_confirmation_email')
    def test_resend_activation_only_emails_inactive_match(self, mock_send):
        response = self.client.post('/api/user/resend_activation/', {'email': 'nobody@example.com'}, format='json')
        self.assertEqual(response.status_code, 200)
        mock_send.assert_not_called()

        # Active users do not get a confirmation link.
        response = self.client.post('/api/user/resend_activation/', {'email': 'ALICE@example.com'}, format='json')
        self.assertEqual(response.status_code, 200)
        mock_send.assert_not_called()

        self.other.is_active = False
        self.other.save()
        response = self.client.post('/api/user/resend_activation/', {'email': 'BOB@example.com'}, format='json')
        self.assertEqual(response.status_code, 200)
        mock_send.assert_called_once()
        self.assertEqual(mock_send.call_args[0][1], self.other)

    @patch('account.views.send_confirmation_email', side_effect=RuntimeError('smtp down'))
    def test_resend_activation_reports_mail_failure(self, mock_send):
        self.other.is_active = False
        self.other.save()
        response = self.client.post('/api/user/resend_activation/', {'email': 'bob@example.com'}, format='json')
        self.assertEqual(response.status_code, 503)

    def test_me_requires_auth_and_returns_only_self(self):
        response = self.client.get('/api/user/me/')
        self.assertEqual(response.status_code, 401)

        self.auth(self.user)
        response = self.client.get('/api/user/me/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['username'], 'alice')
        self.assertEqual(response.data['account']['balance'], '0.00')

    def test_me_patch_updates_own_profile_only(self):
        self.auth(self.user)
        response = self.client.patch('/api/user/me/', {'first_name': 'Alicia'}, format='json')
        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, 'Alicia')

        response = self.client.patch('/api/user/me/', {'email': 'bob@example.com'}, format='json')
        self.assertEqual(response.status_code, 400)

    @patch('account.views.send_confirmation_email')
    def test_email_change_requires_verification_and_revokes_token(self, mock_send):
        token = self.auth(self.user)
        response = self.client.patch('/api/user/me/', {'email': 'New.Address@Example.com'}, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data['requires_verification'])
        self.assertEqual(response.data['email'], 'New.Address@example.com')
        mock_send.assert_called_once()

        self.user.refresh_from_db()
        self.assertEqual(self.user.email, 'New.Address@example.com')
        self.assertFalse(self.user.is_active)
        self.assertFalse(Token.objects.filter(key=token.key).exists())

        # Old token no longer works.
        self.assertEqual(self.client.get('/api/user/me/').status_code, 401)

        # Login is blocked until the new address is confirmed.
        self.client.credentials()
        response = self.client.post('/api/user/login/', {
            'username': 'alice', 'password': 'StrongPass123!',
        }, format='json')
        self.assertEqual(response.status_code, 403)

        # Following the confirmation link reactivates the account.
        uid = urlsafe_base64_encode(force_bytes(self.user.pk))
        token_value = default_token_generator.make_token(self.user)
        response = self.client.get(f'/api/user/active/{uid}/{token_value}/')
        self.assertEqual(response.status_code, 302)
        self.assertIn('activated=1', response.url)
        self.user.refresh_from_db()
        self.assertTrue(self.user.is_active)

        response = self.client.post('/api/user/login/', {
            'username': 'alice', 'password': 'StrongPass123!',
        }, format='json')
        self.assertEqual(response.status_code, 200)

    @patch('account.views.send_confirmation_email', side_effect=RuntimeError('smtp down'))
    def test_email_change_rolls_back_when_mail_fails(self, mock_send):
        self.auth(self.user)
        response = self.client.patch('/api/user/me/', {'email': 'new@example.com'}, format='json')
        self.assertEqual(response.status_code, 503)
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, 'alice@example.com')
        self.assertTrue(self.user.is_active)

    def test_old_account_and_alluser_endpoints_removed(self):
        self.auth(self.user)
        self.assertEqual(self.client.get('/api/user/account/').status_code, 404)
        self.assertEqual(self.client.get('/api/user/allUser/').status_code, 404)
        self.assertEqual(self.client.patch(f'/api/user/update/{self.other.id}/', {'email': 'x@y.com'}).status_code, 404)

    def test_logout_deletes_token(self):
        token = self.auth(self.user)
        response = self.client.post('/api/user/logout/')
        self.assertEqual(response.status_code, 204)
        self.assertFalse(Token.objects.filter(key=token.key).exists())
        response = self.client.get('/api/user/me/')
        self.assertEqual(response.status_code, 401)

    def test_logout_rejects_get(self):
        self.auth(self.user)
        self.assertEqual(self.client.get('/api/user/logout/').status_code, 405)

    def test_password_change_rotates_token_and_checks_old_password(self):
        self.auth(self.user)
        response = self.client.post('/api/user/password_change/', {
            'old_password': 'wrong', 'new_password': 'NewStrongPass123!',
            'new_password2': 'NewStrongPass123!',
        }, format='json')
        self.assertEqual(response.status_code, 400)

        response = self.client.post('/api/user/password_change/', {
            'old_password': 'StrongPass123!', 'new_password': 'short',
            'new_password2': 'short',
        }, format='json')
        self.assertEqual(response.status_code, 400)

        old_token = Token.objects.get(user=self.user)
        response = self.client.post('/api/user/password_change/', {
            'old_password': 'StrongPass123!', 'new_password': 'NewStrongPass123!',
            'new_password2': 'NewStrongPass123!',
        }, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertNotEqual(response.data['token'], old_token.key)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('NewStrongPass123!'))
        self.assertFalse(Token.objects.filter(key=old_token.key).exists())
