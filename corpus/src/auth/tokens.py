"""JWT encode/decode helpers for the sample platform's auth layer.

See ``corpus/docs/auth.md`` for the token format (HS256, ``sub``/``scope``/
``exp`` claims) and the four-step validation sequence implemented by
``auth/middleware.py`` using the functions defined here.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from dataclasses import dataclass


class TokenExpiredError(Exception):
    """Raised when a token's ``exp`` claim is in the past."""


class TokenSignatureError(Exception):
    """Raised when a token's signature does not verify."""


class TokenMalformedError(Exception):
    """Raised when a token does not have the expected three-part structure."""


@dataclass(frozen=True)
class TokenClaims:
    """Decoded, verified claims from an access token."""

    sub: str
    scopes: frozenset[str]
    exp: int


def _b64encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def encode_token(sub: str, scopes: list[str], signing_key: str, expiry_seconds: int) -> str:
    """Encode an HS256 JWT-like token with ``sub``, ``scope``, and ``exp`` claims."""
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "sub": sub,
        "scope": " ".join(scopes),
        "exp": int(time.time()) + expiry_seconds,
    }
    header_b64 = _b64encode(json.dumps(header, separators=(",", ":")).encode())
    payload_b64 = _b64encode(json.dumps(payload, separators=(",", ":")).encode())
    signing_input = f"{header_b64}.{payload_b64}".encode()
    signature = hmac.new(signing_key.encode(), signing_input, hashlib.sha256).digest()
    return f"{header_b64}.{payload_b64}.{_b64encode(signature)}"


def decode_token(token: str, signing_key: str) -> TokenClaims:
    """Verify and decode a token, raising on any validation failure.

    Checks, in order: structural validity, signature, and expiry. Does not
    check that ``sub`` resolves to a known account -- that lookup happens
    one layer up in ``auth/middleware.py``, since it requires an account
    store this module has no dependency on.
    """
    parts = token.split(".")
    if len(parts) != 3:
        raise TokenMalformedError("token must have exactly three dot-separated parts")

    header_b64, payload_b64, signature_b64 = parts
    signing_input = f"{header_b64}.{payload_b64}".encode()
    expected_signature = hmac.new(signing_key.encode(), signing_input, hashlib.sha256).digest()
    actual_signature = _b64decode(signature_b64)
    if not hmac.compare_digest(expected_signature, actual_signature):
        raise TokenSignatureError("token signature does not verify")

    payload = json.loads(_b64decode(payload_b64))
    if payload["exp"] < int(time.time()):
        raise TokenExpiredError("token has expired")

    scopes = frozenset(payload["scope"].split()) if payload["scope"] else frozenset()
    return TokenClaims(sub=payload["sub"], scopes=scopes, exp=payload["exp"])
