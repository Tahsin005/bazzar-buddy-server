from decimal import Decimal, InvalidOperation

from rest_framework import viewsets, generics
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.filters import SearchFilter
from rest_framework.permissions import AllowAny, IsAuthenticated, IsAuthenticatedOrReadOnly, SAFE_METHODS

from shortlisted.pagination import StandardResultsSetPagination
from .models import Product, Category, Review
from .serializers import ProductSerializer, CategorySerializer, ReviewSerializer


def parse_int_param(params, name):
    value = params.get(name)
    if value in (None, ''):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        raise ValidationError({name: 'Must be an integer.'})


def parse_decimal_param(params, name):
    value = params.get(name)
    if value in (None, ''):
        return None
    try:
        return Decimal(value)
    except (InvalidOperation, TypeError, ValueError):
        raise ValidationError({name: 'Must be a number.'})


class IsOwnerOrReadOnly(IsAuthenticatedOrReadOnly):
    """Authenticated users can create; only the owner can modify or delete."""

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True
        owner_id = getattr(obj, 'added_by_id', None)
        return owner_id is not None and owner_id == request.user.id


class IsReviewOwnerOrReadOnly(IsAuthenticatedOrReadOnly):
    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True
        return obj.user_id == request.user.id


class ProductViewSet(viewsets.ModelViewSet):
    queryset = Product.objects.select_related('added_by', 'bought_by').prefetch_related('categories').order_by('-id')
    serializer_class = ProductSerializer
    permission_classes = [IsOwnerOrReadOnly]
    pagination_class = StandardResultsSetPagination
    filter_backends = [SearchFilter]
    search_fields = ['name', 'categories__name', 'categories__slug']

    def get_queryset(self):
        queryset = super().get_queryset()
        params = self.request.query_params

        categories = [slug for slug in params.getlist('categories__slug') if slug]
        if categories:
            queryset = queryset.filter(categories__slug__in=categories)

        max_price = parse_decimal_param(params, 'max_price')
        if max_price is not None:
            if max_price < 0:
                raise ValidationError({'max_price': 'Must be zero or greater.'})
            queryset = queryset.filter(price__lte=max_price)

        available = params.get('available')
        if available is not None:
            lowered = available.lower()
            if lowered in ('true', '1'):
                queryset = queryset.filter(bought_by__isnull=True)
            elif lowered in ('false', '0'):
                queryset = queryset.filter(bought_by__isnull=False)
            else:
                raise ValidationError({'available': 'Must be true or false.'})

        added_by = parse_int_param(params, 'added_by')
        if added_by is not None:
            queryset = queryset.filter(added_by_id=added_by)

        bought_by = parse_int_param(params, 'bought_by')
        if bought_by is not None:
            queryset = queryset.filter(bought_by_id=bought_by)

        return queryset.distinct()

    def perform_create(self, serializer):
        serializer.save(added_by=self.request.user)


class CategoryViewSet(viewsets.ReadOnlyModelViewSet):
    """Public read-only list of categories used by the browse/list forms."""

    queryset = Category.objects.all().order_by('name')
    serializer_class = CategorySerializer
    permission_classes = [AllowAny]


class ReviewViewSet(viewsets.ModelViewSet):
    queryset = Review.objects.select_related('user', 'product').all().order_by('-id')
    serializer_class = ReviewSerializer
    permission_classes = [IsReviewOwnerOrReadOnly]
    filter_backends = []

    def get_queryset(self):
        queryset = super().get_queryset()
        product_id = parse_int_param(self.request.query_params, 'product__id')
        if product_id is not None:
            queryset = queryset.filter(product_id=product_id)
        return queryset

    def perform_create(self, serializer):
        product = serializer.validated_data['product']
        user = self.request.user
        if product.added_by_id != user.id and product.bought_by_id != user.id:
            raise PermissionDenied('Only the seller or the buyer can review this product.')
        if Review.objects.filter(product=product, user=user).exists():
            raise ValidationError({'detail': 'You have already reviewed this product.'})
        serializer.save(user=user)


class ProductsBoughtByUserAPIView(generics.ListAPIView):
    serializer_class = ProductSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = StandardResultsSetPagination

    def get_queryset(self):
        return (
            Product.objects.filter(bought_by=self.request.user)
            .select_related('added_by', 'bought_by')
            .prefetch_related('categories')
            .order_by('-bought_at', '-id')
        )


class ProductsAddedByUserAPIView(generics.ListAPIView):
    serializer_class = ProductSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = StandardResultsSetPagination

    def get_queryset(self):
        return (
            Product.objects.filter(added_by=self.request.user)
            .select_related('added_by', 'bought_by')
            .prefetch_related('categories')
            .order_by('-id')
        )
