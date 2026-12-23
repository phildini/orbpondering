"""Pocket ID OIDC authentication for Django admin via social-app-django.

Only allowlisted email addresses can sign in to the Django admin, and the admin
session must come from OIDC. Regular app users continue to use stagedoor.
"""

from __future__ import annotations

from django.conf import settings
from django.http import HttpResponse
from django.shortcuts import redirect, render
from social_core.exceptions import AuthPolicyError

ADMIN_OIDC_SESSION_KEY = "admin_oidc_authenticated"
ADMIN_OIDC_CALLBACK_PREFIX = "/social-auth/complete/oidc"


def _admin_emails() -> set[str]:
    return {
        str(item).strip().lower()
        for item in getattr(settings, "OIDC_ADMIN_EMAILS", [])
        if str(item).strip()
    }


def require_admin_email(backend, details, response, *args, **kwargs):
    """Pipeline step: reject any OIDC identity that is not an allowed admin."""
    email = (details.get("email") or "").strip().lower()
    if not email or email not in _admin_emails():
        raise AuthPolicyError(backend)
    if isinstance(response, dict) and response.get("email_verified") is False:
        raise AuthPolicyError(backend)
    return None


def grant_admin(backend, user=None, *args, **kwargs):
    """Pipeline step: give an allowlisted OIDC user Django admin access."""
    if user is None:
        return None
    changed = False
    if not user.is_staff:
        user.is_staff = True
        changed = True
    if not user.is_superuser:
        user.is_superuser = True
        changed = True
    if changed:
        user.save(update_fields=["is_staff", "is_superuser"])
    return None


def admin_oidc_login(request):
    """Send the Django admin login to Pocket ID via social-app-django."""
    if not (settings.SOCIAL_AUTH_OIDC_KEY and settings.SOCIAL_AUTH_OIDC_SECRET):
        return HttpResponse(
            "Admin SSO is not configured.",
            status=503,
            content_type="text/plain",
        )
    next_url = request.GET.get("next") or "/admin/"
    if not next_url.startswith("/") or next_url.startswith("//"):
        next_url = "/admin/"
    return render(
        request,
        "accounts/oidc_login_redirect.html",
        {"next": next_url},
    )


def admin_oidc_denied(request):
    """Landing page for an OIDC identity that is not an allowed admin."""
    return HttpResponse(
        "This account is not allowed to access the admin.",
        status=403,
        content_type="text/plain",
    )


class AdminOIDCMiddleware:
    """Gate Django admin behind an OIDC session and mark OIDC callbacks."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if (
            request.path.startswith("/admin/")
            and not request.path.startswith("/admin/login/")
            and not request.path.startswith("/admin/logout/")
            and request.user.is_authenticated
            and not request.session.get(ADMIN_OIDC_SESSION_KEY)
        ):
            return redirect("admin_oidc_login")

        response = self.get_response(request)

        if (
            request.path.startswith(ADMIN_OIDC_CALLBACK_PREFIX)
            and request.user.is_authenticated
            and not request.session.get(ADMIN_OIDC_SESSION_KEY)
        ):
            request.session[ADMIN_OIDC_SESSION_KEY] = True
            request.session.save()
        return response
