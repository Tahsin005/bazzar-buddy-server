from django.urls import path, include

urlpatterns = [
    path('user/', include('account.urls')),
    path('product/', include('product.urls')),
    path('transaction/', include('transaction.urls')),
]
