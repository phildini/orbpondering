"""Tests for staff OIDC login via social-app-django."""

from urllib.parse import parse_qs, urlparse

import pytest
from django.contrib.auth import get_user_model
from social_core.backends.open_id_connect import OpenIdConnectAuth
from social_core.pipeline.social_auth import associate_by_email

from orbpondering_web.accounts.oidc import grant_admin


def _configure(settings) -> None:
    settings.SOCIAL_AUTH_OIDC_KEY = "test-client"
    settings.SOCIAL_AUTH_OIDC_SECRET = "test-secret"
    settings.OIDC_ADMIN_GROUPS = ["admins"]


def _mock_oidc_config(monkeypatch) -> None:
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


@pytest.mark.parametrize("method", ["get", "post"])
def test_oidc_begin_redirects_to_provider(
    client, settings, db, monkeypatch, method
):
    _configure(settings)
    _mock_oidc_config(monkeypatch)
    if method == "get":
        response = client.get("/login/oidc")
    else:
        response = client.post("/login/oidc", {"next": "/admin/"})
    assert response.status_code == 302
    location = response.url
    assert location.startswith("https://auth.galaxybrain.co/authorize?")
    query = parse_qs(urlparse(location).query)
    assert query["client_id"] == ["test-client"]
    assert query["response_type"] == ["code"]
    assert set(query["scope"][0].split()) == {
        "openid",
        "email",
        "profile",
        "groups",
    }
    assert query["code_challenge_method"] == ["S256"]
    assert "code_challenge" in query
    assert query["redirect_uri"][0].endswith("/complete/oidc")
    assert "state" in query
    assert "nonce" in query


def test_admin_login_redirects_to_oidc_when_configured(client, settings):
    _configure(settings)
    response = client.get("/admin/login/?next=/admin/accounts/")
    assert response.status_code == 302
    parsed = urlparse(response.url)
    assert parsed.path == "/login/oidc"
    assert parse_qs(parsed.query) == {"next": ["/admin/accounts/"]}


def test_admin_login_renders_django_login_when_unconfigured(client, settings, db):
    settings.SOCIAL_AUTH_OIDC_KEY = ""
    settings.SOCIAL_AUTH_OIDC_SECRET = ""
    response = client.get("/admin/login/")
    assert response.status_code == 200
    assert "csrfmiddlewaretoken" in response.content.decode()


def test_pipeline_contains_required_steps(settings):
    pipeline = settings.SOCIAL_AUTH_PIPELINE
    assert "social_core.pipeline.social_auth.associate_by_email" in pipeline
    assert "orbpondering_web.accounts.oidc.grant_admin" in pipeline
    assert pipeline.index("orbpondering_web.accounts.oidc.grant_admin") > pipeline.index(
        "social_core.pipeline.user.create_user"
    )


class _GroupsBackend:
    def __init__(self, groups):
        self.groups = groups

    def get_user_groups(self, response):
        return self.groups


def test_grant_admin_upgrades_existing_admin_user(db, settings):
    _configure(settings)
    user = get_user_model().objects.create_user(
        username="oidc-admin", email="admin@example.com"
    )
    assert not user.is_staff
    assert not user.is_superuser
    grant_admin(backend=_GroupsBackend(["admins"]), user=user)
    user.refresh_from_db()
    assert user.is_staff
    assert user.is_superuser


def test_grant_admin_leaves_non_admin_user_unchanged(db, settings):
    _configure(settings)
    user = get_user_model().objects.create_user(
        username="oidc-user", email="user@example.com"
    )
    grant_admin(backend=_GroupsBackend(["users"]), user=user)
    user.refresh_from_db()
    assert not user.is_staff
    assert not user.is_superuser


def test_grant_admin_upgrades_fresh_admin_user(db, settings):
    _configure(settings)
    user = get_user_model().objects.create_user(
        username="new-admin", email="new-admin@example.com"
    )
    grant_admin(backend=_GroupsBackend(["admins", "other"]), user=user)
    user.refresh_from_db()
    assert user.is_staff
    assert user.is_superuser


def test_pipeline_adopts_existing_user_by_email(db):
    user = get_user_model().objects.create_user(
        username="existing", email="person@example.com"
    )

    class _UserStorage:
        def get_users_by_email(self, email):
            return [user] if email == "person@example.com" else []

    class _Storage:
        user = _UserStorage()

    class _Strategy:
        storage = _Storage()

    class _Backend:
        strategy = _Strategy()

    result = associate_by_email(
        backend=_Backend(), details={"email": "person@example.com"}
    )
    assert result == {"user": user, "is_new": False}
