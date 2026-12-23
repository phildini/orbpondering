"""Tests for Pocket ID admin SSO via social-app-django."""

from urllib.parse import parse_qs, urlparse

import pytest
from django.contrib.auth import get_user_model
from django.contrib.sessions.backends.db import SessionStore
from django.http import HttpResponse
from django.test import RequestFactory
from social_core.backends.open_id_connect import OpenIdConnectAuth
from social_core.exceptions import AuthPolicyError

from orbpondering_web.accounts.oidc import (
    ADMIN_OIDC_SESSION_KEY,
    AdminOIDCMiddleware,
    grant_admin,
    require_admin_email,
)


def _configure(settings) -> None:
    settings.SOCIAL_AUTH_OIDC_KEY = "test-client"
    settings.SOCIAL_AUTH_OIDC_SECRET = "test-secret"
    settings.OIDC_ADMIN_EMAILS = ["admin@example.com"]


def test_admin_login_renders_social_auth_form(client, settings):
    _configure(settings)
    response = client.get("/admin/login/")
    assert response.status_code == 200
    html = response.content.decode()
    assert 'action="/social-auth/login/oidc/"' in html
    assert 'name="next" value="/admin/"' in html
    assert "csrfmiddlewaretoken" in html


def test_admin_login_503_when_unconfigured(client, settings):
    settings.SOCIAL_AUTH_OIDC_KEY = ""
    settings.SOCIAL_AUTH_OIDC_SECRET = ""
    response = client.get("/admin/login/")
    assert response.status_code == 503


def test_admin_requires_oidc_session(client, settings, db):
    _configure(settings)
    user = get_user_model().objects.create_user(
        username="stagedoor-admin", email="admin@example.com", is_staff=True
    )
    client.force_login(user)
    response = client.get("/admin/")
    assert response.status_code == 302
    assert response.url == "/admin/login/"
    session = client.session
    session[ADMIN_OIDC_SESSION_KEY] = True
    session.save()
    response = client.get("/admin/")
    assert response.status_code == 200


def test_require_admin_email_allows_allowlisted(settings):
    _configure(settings)
    assert (
        require_admin_email(
            backend=None,
            details={"email": "admin@example.com"},
            response={"email_verified": True},
        )
        is None
    )


@pytest.mark.parametrize(
    "details,response",
    [
        ({"email": "other@example.com"}, {"email_verified": True}),
        ({"email": "admin@example.com"}, {"email_verified": False}),
        ({}, {"email_verified": True}),
    ],
)
def test_require_admin_email_rejects(settings, details, response):
    _configure(settings)
    with pytest.raises(AuthPolicyError):
        require_admin_email(backend=None, details=details, response=response)


def test_require_admin_email_rejects_empty_allowlist(settings):
    _configure(settings)
    settings.OIDC_ADMIN_EMAILS = []
    with pytest.raises(AuthPolicyError):
        require_admin_email(
            backend=None,
            details={"email": "admin@example.com"},
            response={"email_verified": True},
        )


def test_grant_admin(db):
    user = get_user_model().objects.create_user(
        username="oidc-admin", email="admin@example.com"
    )
    assert not user.is_staff
    assert not user.is_superuser
    grant_admin(backend=None, user=user)
    user.refresh_from_db()
    assert user.is_staff
    assert user.is_superuser


def test_social_auth_begin_redirects_to_pocket_id(
    client, settings, db, monkeypatch
):
    _configure(settings)
    monkeypatch.setattr(
        OpenIdConnectAuth,
        "oidc_config",
        lambda self: {
            "issuer": "https://auth.galaxybrain.co",
            "authorization_endpoint": "https://auth.galaxybrain.co/authorize",
            "token_endpoint": "https://auth.galaxybrain.co/api/oidc/token",
            "userinfo_endpoint": "https://auth.galaxybrain.co/api/oidc/userinfo",
            "jwks_uri": "https://auth.galaxybrain.co/.well-known/jwks.json",
            "token_endpoint_auth_methods_supported": [
                "client_secret_basic",
                "client_secret_post",
            ],
        },
    )
    response = client.post("/social-auth/login/oidc/", {"next": "/admin/"})
    assert response.status_code == 302
    location = response.url
    assert location.startswith("https://auth.galaxybrain.co/authorize?")
    query = parse_qs(urlparse(location).query)
    assert query["client_id"] == ["test-client"]
    assert query["response_type"] == ["code"]
    assert set(query["scope"][0].split()) == {"openid", "email", "profile"}
    assert query["code_challenge_method"] == ["S256"]
    assert query["redirect_uri"][0].endswith("/social-auth/complete/oidc/")
    assert "state" in query
    assert "nonce" in query


def test_oidc_denied_view(client):
    response = client.get("/oidc/denied/")
    assert response.status_code == 403


def test_pipeline_contains_admin_steps(settings):
    assert "orbpondering_web.accounts.oidc.require_admin_email" in settings.SOCIAL_AUTH_PIPELINE
    assert "social_core.pipeline.social_auth.associate_by_email" in settings.SOCIAL_AUTH_PIPELINE
    assert "orbpondering_web.accounts.oidc.grant_admin" in settings.SOCIAL_AUTH_PIPELINE


def test_middleware_marks_oidc_callback_session(db):
    user = get_user_model().objects.create_user(
        username="oidc-admin", email="admin@example.com"
    )
    request = RequestFactory().get("/social-auth/complete/oidc/")
    request.user = user
    request.session = SessionStore()
    middleware = AdminOIDCMiddleware(lambda req: HttpResponse("ok"))
    middleware(request)
    assert request.session.get(ADMIN_OIDC_SESSION_KEY) is True
