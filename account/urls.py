from django.urls import path

from . import views

urlpatterns = [
    path('register/', views.UserRegistrationAPIView.as_view(), name='register'),
    path('active/<uid64>/<token>/', views.activate, name='active'),
    path('login/', views.UserLoginApiView.as_view(), name='login'),
    path('resend_activation/', views.ResendActivationApiView.as_view(), name='resend-activation'),
    path('logout/', views.UserLogoutApiView.as_view(), name='logout'),
    path('me/', views.MeApiView.as_view(), name='me'),
    path('password_change/', views.PasswordChangeApiView.as_view(), name='password_change'),
]
