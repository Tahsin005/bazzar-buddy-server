from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path('admin/', admin.site.urls),
    # Canonical API prefix. The client uses /api/v1/...
    path('api/v1/', include('shortlisted.api_urls')),
    # Backwards-compatible alias for older clients/scripts.
    path('api/', include('shortlisted.api_urls')),
]
