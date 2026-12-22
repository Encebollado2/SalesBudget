from django.urls import path

from .views import (
    LoginView,
    PerfilView,
    LogoutView,
)

app_name = "api"

urlpatterns = [
    path("auth/login/", LoginView.as_view(), name="login"),
    path("auth/me/", PerfilView.as_view(), name="perfil"),
    path("auth/logout/", LogoutView.as_view(), name="logout"),
]