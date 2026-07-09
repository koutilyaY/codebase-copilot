"""Auth middleware: resolves a bearer token to a Principal for every request.

Implements the four-step validation sequence from ``corpus/docs/auth.md``:
presence/well-formedness, signature, expiry, and account lookup, in that
order, short-circuiting with a 401 on the first failure.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from corpus.src.auth.tokens import (
    TokenExpiredError,
    TokenMalformedError,
    TokenSignatureError,
    decode_token,
)


class AuthError(Exception):
    """Raised for any 401-worthy auth failure (missing, malformed, expired,
    bad signature, or unknown/suspended account)."""


class ForbiddenError(Exception):
    """Raised when a valid principal lacks a required scope (403, not 401)."""


@dataclass(frozen=True)
class Principal:
    """The resolved identity attached to a request after successful auth."""

    account_id: str
    scopes: frozenset[str]


class AccountStore(Protocol):
    """Narrow interface for looking up whether an account is active."""

    def is_active(self, account_id: str) -> bool:
        ...


class AuthMiddleware:
    """Validates a bearer token and resolves it to a ``Principal``."""

    def __init__(self, signing_key: str, account_store: AccountStore) -> None:
        self._signing_key = signing_key
        self._account_store = account_store

    def authenticate(self, authorization_header: str | None) -> Principal:
        """Run all four validation steps and return the resolved Principal.

        Raises ``AuthError`` (mapped to HTTP 401 by the caller) if the
        header is missing, the token is malformed, the signature does not
        verify, the token is expired, or the account is unknown/suspended.
        """
        if not authorization_header or not authorization_header.startswith("Bearer "):
            raise AuthError("missing or malformed Authorization header")

        token = authorization_header.removeprefix("Bearer ").strip()
        try:
            claims = decode_token(token, self._signing_key)
        except (TokenMalformedError, TokenSignatureError, TokenExpiredError) as exc:
            raise AuthError(str(exc)) from exc

        if not self._account_store.is_active(claims.sub):
            raise AuthError(f"account {claims.sub} is unknown or suspended")

        return Principal(account_id=claims.sub, scopes=claims.scopes)

    @staticmethod
    def require_scope(principal: Principal, scope: str) -> None:
        """Raise ``ForbiddenError`` (mapped to HTTP 403) if scope is missing."""
        if scope not in principal.scopes:
            raise ForbiddenError(f"principal {principal.account_id} lacks scope '{scope}'")
