"""Pruebas unitarias de la validación de tokens JWT (TokenVerifier)."""
import pytest

from app.core.config import settings
from app.core.exceptions import AuthenticationError
from app.core.security import CurrentUser, Role, TokenVerifier
from tests.auth_helpers import TokenFactory

# ---------------------------------------------------------------- TokenVerifier


def test_valid_token_returns_user_with_known_roles(token_factory):
    token = token_factory.token(
        roles=["agendador", "offline_access"], sub="abc", email="ana@piedrazul.com", name="Ana Ruiz"
    )

    user = token_factory.verifier().verify(token)

    assert user == CurrentUser(
        user_id="abc",
        email="ana@piedrazul.com",
        full_name="Ana Ruiz",
        roles=frozenset({Role.AGENDADOR}),
    )


def test_expired_token_is_rejected(token_factory):
    with pytest.raises(AuthenticationError, match="expiró"):
        token_factory.verifier().verify(token_factory.token(expires_in=-60))


@pytest.mark.parametrize(
    "claims",
    [
        {"issuer": "http://otro-servidor/realms/piedrazul"},
        {"audience": "otro-cliente"},
    ],
    ids=["otro-emisor", "otra-audiencia"],
)
def test_token_for_another_issuer_or_audience_is_rejected(token_factory, claims):
    with pytest.raises(AuthenticationError):
        token_factory.verifier().verify(token_factory.token(**claims))


def test_token_signed_with_another_key_is_rejected(token_factory):
    impostor = TokenFactory(kid=token_factory.kid)

    with pytest.raises(AuthenticationError):
        token_factory.verifier().verify(impostor.token())


def test_token_without_subject_is_rejected(token_factory):
    with pytest.raises(AuthenticationError):
        token_factory.verifier().verify(token_factory.token(sub=""))


def test_malformed_token_is_rejected(token_factory):
    with pytest.raises(AuthenticationError):
        token_factory.verifier().verify("no-es-un-jwt")


def test_unknown_key_reloads_keys_once_before_rejecting(token_factory):
    fetches = []

    def fetch_jwks():
        fetches.append(1)
        return {"keys": [token_factory.jwk]}

    verifier = TokenVerifier(settings.keycloak_issuer, settings.keycloak_client_id, fetch_jwks)
    verifier.verify(token_factory.token())
    verifier.verify(token_factory.token())

    with pytest.raises(AuthenticationError):
        verifier.verify(token_factory.token(kid="llave-rotada"))

    assert len(fetches) == 2
