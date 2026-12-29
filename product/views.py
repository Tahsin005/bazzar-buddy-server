from rest_framework import viewsets, generics
from rest_framework.permissions import IsAuthenticated
from rest_framework.filters import SearchFilter
from django_filters.rest_framework import DjangoFilterBackend

from shortlisted.pagination import StandardResultsSetPagination
from .models import Product, Category, Review
from .serializers import ProductSerializer, CategorySerializer, ReviewSerializer


class ProductViewSet(viewsets.ModelViewSet):
    queryset = Product.objects.all().order_by('-id')
    serializer_class = ProductSerializer
    pagination_class = StandardResultsSetPagination
    filter_backends = [DjangoFilterBackend, SearchFilter]
    search_fields = ['name', 'categories__name', 'categories__slug']

    def get_queryset(self):
        queryset = super().get_queryset()
        categories = self.request.query_params.getlist('categories__slug', None)
        max_price = self.request.query_params.get('max_price', None)
        available = self.request.query_params.get('available', None)
        added_by = self.request.query_params.get('added_by', None)
        bought_by = self.request.query_params.get('bought_by', None)

        if categories:
            queryset = queryset.filter(categories__slug__in=categories)

        if max_price:
            try:
                max_price = int(max_price)
                queryset = queryset.filter(price__lte=max_price)
            except ValueError:
                pass

        if available and available.lower() in ('true', '1'):
            queryset = queryset.filter(bought_by__isnull=True)

        if added_by:
            queryset = queryset.filter(added_by_id=added_by)

        if bought_by:
            queryset = queryset.filter(bought_by_id=bought_by)

        return queryset.distinct()


class CategoryViewSet(viewsets.ModelViewSet):
    queryset = Category.objects.all().order_by('name')
    serializer_class = CategorySerializer


class ReviewViewSet(viewsets.ModelViewSet):
    queryset = Review.objects.all().order_by('-id')
    serializer_class = ReviewSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['product__id']


class ProductsBoughtByUserAPIView(generics.ListAPIView):
    serializer_class = ProductSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = StandardResultsSetPagination

    def get_queryset(self):
        return Product.objects.filter(bought_by=self.request.user).order_by('-id')


class ProductsAddedByUserAPIView(generics.ListAPIView):
    serializer_class = ProductSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = StandardResultsSetPagination

    def get_queryset(self):
        return Product.objects.filter(added_by=self.request.user).order_by('-id')
