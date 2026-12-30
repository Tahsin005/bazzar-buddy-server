import logging

from django.conf import settings
from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import EmailMultiAlternatives
from django.db import IntegrityError, transaction
from django.shortcuts import redirect
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from .models import UserAccount
from .serializers import (
    PasswordChangeSerializer,
    UserLoginSerializer,
    UserProfileUpdateSerializer,
    UserRegistrationSerializer,
    build_me_payload,
)

logger = logging.getLogger(__name__)


def send_confirmation_email(request, user):
    token = default_token_generator.make_token(user)
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    confirm_link = (
        f"{settings.BACKEND_URL.rstrip('/')}"
        f"{reverse('active', kwargs={'uid64': uid, 'token': token})}"
    )
    email_body = render_to_string('confirm_email.html', {'confirm_link': confirm_link})
    email = EmailMultiAlternatives(
        'Confirm Your Email',
        '',
        to=[user.email],
    )
    email.attach_alternative(email_body, 'text/html')
    email.send()


def issue_token(user):
    """Create a fresh token, invalidating any previous one for this user."""
    Token.objects.filter(user=user).delete()
    return Token.objects.create(user=user)


class UserRegistrationAPIView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'register'
    serializer_class = UserRegistrationSerializer

    def post(self, request):
        serializer = self.serializer_class(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            with transaction.atomic():
                user = serializer.save()
                send_confirmation_email(request, user)
        except IntegrityError:
            # Backstop for the database-level case-insensitive email index.
            return Response(
                {'email': ['An account with this email already exists.']},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except Exception:
            logger.exception('Failed to send confirmation email for user %s', serializer.validated_data.get('username'))
            return Response(
                {'detail': 'Could not send the confirmation email. Please try again later.'},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        return Response(
            {'detail': 'Check your email for the confirmation link.'},
            status=status.HTTP_201_CREATED,
        )


def activate(request, uid64, token):
    user = None
    try:
        uid = urlsafe_base64_decode(uid64).decode()
        user = User.objects.get(pk=uid)
    except (TypeError, ValueError, OverflowError, UnicodeDecodeError, User.DoesNotExist):
        user = None

    if user is not None and default_token_generator.check_token(user, token):
        if not user.is_active:
            user.is_active = True
            user.save(update_fields=['is_active'])
        return redirect(f"{settings.FRONTEND_URL.rstrip('/')}/login?activated=1")
    return redirect(f"{settings.FRONTEND_URL.rstrip('/')}/login?activated=0")


class ResendActivationApiView(APIView):
    """Send a fresh confirmation link to an inactive user.

    Always returns the same response so the endpoint cannot be used to probe
    which email addresses have accounts.
    """

    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'resend_activation'

    def post(self, request):
        email = str(request.data.get('email', '')).strip()
        generic = Response(
            {'detail': 'If an unverified account exists for that email, a new confirmation link has been sent.'},
            status=status.HTTP_200_OK,
        )
        if not email:
            return generic

        user = User.objects.filter(email__iexact=email, is_active=False).order_by('id').first()
        if user is None:
            return generic

        try:
            send_confirmation_email(request, user)
        except Exception:
            logger.exception('Failed to resend confirmation email for user %s', user.pk)
            return Response(
                {'detail': 'Could not send the confirmation email. Please try again later.'},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        return generic


class UserLoginApiView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'login'

    def post(self, request):
        serializer = UserLoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        username = serializer.validated_data['username']
        password = serializer.validated_data['password']

        user = authenticate(request=request, username=username, password=password)
        if user is None:
            existing = User.objects.filter(username=username).first()
            if existing and not existing.is_active and existing.check_password(password):
                return Response(
                    {'detail': 'Please confirm your email address before logging in.'},
                    status=status.HTTP_403_FORBIDDEN,
                )
            return Response(
                {'detail': 'Invalid username or password.'},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        token = issue_token(user)
        payload = build_me_payload(user)
        return Response({'token': token.key, **payload})


class UserLogoutApiView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        Token.objects.filter(user=request.user).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeApiView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(build_me_payload(request.user))

    def patch(self, request):
        serializer = UserProfileUpdateSerializer(
            instance=request.user,
            data=request.data,
            partial=True,
        )
        serializer.is_valid(raise_exception=True)

        new_email = serializer.validated_data.get('email')
        old_email = request.user.email or ''
        email_changed = new_email is not None and new_email.lower() != old_email.lower()

        if email_changed:
            # Changing the email address requires re-verification: deactivate the
            # account, revoke the current token and send a confirmation link to the
            # new address. If the email cannot be sent, roll everything back.
            try:
                with transaction.atomic():
                    user = serializer.save()
                    user.is_active = False
                    user.save(update_fields=['is_active'])
                    send_confirmation_email(request, user)
            except IntegrityError:
                return Response(
                    {'email': ['An account with this email already exists.']},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            except Exception:
                logger.exception('Failed to send email-change confirmation for user %s', request.user.pk)
                return Response(
                    {'detail': 'Could not send the confirmation email. Please try again later.'},
                    status=status.HTTP_503_SERVICE_UNAVAILABLE,
                )
            Token.objects.filter(user=user).delete()
            return Response({
                'detail': 'We sent a confirmation link to your new email address. Confirm it before logging in again.',
                'requires_verification': True,
                'email': user.email,
            })

        try:
            serializer.save()
        except IntegrityError:
            return Response(
                {'email': ['An account with this email already exists.']},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(build_me_payload(request.user))


class PasswordChangeApiView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'password_change'

    def post(self, request):
        serializer = PasswordChangeSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        # Invalidate the old token and issue a fresh one so other sessions are logged out.
        Token.objects.filter(user=user).delete()
        token = Token.objects.create(user=user)
        return Response({
            'detail': 'Password changed successfully.',
            'token': token.key,
        })
