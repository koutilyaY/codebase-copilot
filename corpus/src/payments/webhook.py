"""Signature verification and parsing for Meridian Pay webhooks.

See ``corpus/docs/payment-gateway.md`` for why every webhook must be
signature-verified before being processed: an unsigned or forged webhook
could otherwise be used to mark an unpaid order as paid.
"""

from __future__ import annotations

import hashlib
import hmac
import json

from corpus.src.common.errors import InvalidWebhookSignatureError
from corpus.src.payments.models import ChargeStatus, WebhookEvent

SIGNATURE_HEADER = "X-Meridian-Signature"


def compute_signature(payload_bytes: bytes, secret: str) -> str:
    """Compute the HMAC-SHA256 signature Meridian would send for a payload."""
    digest = hmac.new(secret.encode("utf-8"), payload_bytes, hashlib.sha256)
    return digest.hexdigest()


def verify_signature(payload_bytes: bytes, signature: str, secret: str) -> bool:
    """Return True if ``signature`` matches the expected HMAC for ``payload_bytes``.

    Uses ``hmac.compare_digest`` for a constant-time comparison so this
    check does not leak timing information about the expected signature.
    """
    expected = compute_signature(payload_bytes, secret)
    return hmac.compare_digest(expected, signature)


def parse_webhook(payload_bytes: bytes, signature: str, secret: str) -> WebhookEvent:
    """Verify and parse an incoming webhook payload into a ``WebhookEvent``.

    Raises ``InvalidWebhookSignatureError`` if the signature does not
    verify; callers must reject the request with a 401 in that case and
    must not process the payload.
    """
    if not verify_signature(payload_bytes, signature, secret):
        raise InvalidWebhookSignatureError("webhook signature does not match payload")

    data = json.loads(payload_bytes)
    return WebhookEvent(
        event_id=data["event_id"],
        charge_id=data["charge_id"],
        status=ChargeStatus(data["status"]),
    )
