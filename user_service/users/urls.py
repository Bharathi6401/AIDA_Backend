from django.urls import path
from . import views
from rest_framework.routers import DefaultRouter

urlpatterns = [
    path("login_user", views.LoginUser.as_view(), name="login_user"),
    path("create_user", views.RegisterUser.as_view(), name="create_user"),
    path("refresh_token", views.RefreshTokenGenerate.as_view(), name="refresh_token"),
    path("sample", views.LocationList.as_view(), name="sample"),
]
