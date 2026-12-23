"""Root URL configuration."""

from django.contrib import admin
from django.urls import include, path

from orbpondering_web.accounts.oidc import admin_oidc_denied, admin_oidc_login

urlpatterns = [
    path("admin/login/", admin_oidc_login, name="admin_oidc_login"),
    path("admin/", admin.site.urls),
    path("oidc/denied/", admin_oidc_denied, name="admin_oidc_denied"),
    path("social-auth/", include("social_django.urls", namespace="social")),
    path("api/", include("orbpondering_web.api.urls")),
    path("auth/", include("stagedoor.urls", namespace="stagedoor")),
    path("accounts/", include("orbpondering_web.accounts.urls")),
    path("", include("orbpondering_web.frontend.urls")),
]
