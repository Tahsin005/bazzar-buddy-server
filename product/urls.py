from django.urls import include, path
from rest_framework.routers import DefaultRouter

from transaction import views as transaction_views
from . import views

router = DefaultRouter()
router.register('list', views.ProductViewSet)
router.register('category', views.CategoryViewSet)
router.register('review', views.ReviewViewSet)

urlpatterns = [
    path('', include(router.urls)),
    path('buy/', transaction_views.ProductBuyAPIView.as_view(), name='buy'),
    path('bought/', views.ProductsBoughtByUserAPIView.as_view(), name='products-bought'),
    path('added/', views.ProductsAddedByUserAPIView.as_view(), name='products-added'),
]
