from django.contrib import admin
from django.urls import path, include
from django.http import JsonResponse
from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView,
)
from ninja import NinjaAPI
from django.http import JsonResponse
from django.conf import settings
from django.conf.urls.static import static

api = NinjaAPI()


def health_check():
    return JsonResponse({"status": "healthy", "service": "user-service"})


urlpatterns = [
    path("admin/", admin.site.urls),
    path("auth/", include("users.urls")),
    path("api/", api.urls),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
