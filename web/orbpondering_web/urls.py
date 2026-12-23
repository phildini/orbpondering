"""Root URL configuration."""

from django.contrib import admin
from django.urls import include, path

from orbpondering_web.accounts import oidc

urlpatterns = [
    path("login/oidc", oidc.oidc_begin),
    path("", include("social_django.urls", namespace="social")),
    path("admin/login/", oidc.admin_login, name="admin_oidc_login"),
    path("admin/", admin.site.urls),
    path("api/", include("orbpondering_web.api.urls")),
    path("auth/", include("stagedoor.urls", namespace="stagedoor")),
    path("accounts/", include("orbpondering_web.accounts.urls")),
    path("", include("orbpondering_web.frontend.urls")),
]
