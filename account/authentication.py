from datetime import timedelta

from django.conf import settings
from django.utils import timezone
from rest_framework.authentication import TokenAuthentication
from rest_framework.exceptions import AuthenticationFailed


class ExpiringTokenAuthentication(TokenAuthentication):
    """DRF token authentication with a configurable maximum age.

    Tokens are rotated on login and password change. Any token older than
    ``TOKEN_TTL_DAYS`` (default 14) is deleted and rejected with 401, forcing
    the client to log in again.
    """

    def authenticate_credentials(self, key):
        user, token = super().authenticate_credentials(key)
        ttl_days = getattr(settings, 'TOKEN_TTL_DAYS', 14)
        if ttl_days and token.created < timezone.now() - timedelta(days=ttl_days):
            token.delete()
            raise AuthenticationFailed('Token has expired. Please log in again.')
        return user, token
