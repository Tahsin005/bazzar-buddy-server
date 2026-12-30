from django.urls import path

from . import views

urlpatterns = [
    path('deposit/', views.TransactionAPIView.as_view(), name='deposit'),
    path('transactions/', views.UserTransactionsAPIView.as_view(), name='user-transactions'),
]
