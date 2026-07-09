"""Data models for the payment gateway client.

See ``corpus/docs/payment-gateway.md`` for the authorization, retry, and
refund semantics these models participate in.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class ChargeStatus(str, Enum):
    """Status of a charge as reported by Meridian Pay."""

    AUTHORIZED = "AUTHORIZED"
    DECLINED = "DECLINED"
    PENDING = "PENDING"
    REFUNDED = "REFUNDED"
    PARTIALLY_REFUNDED = "PARTIALLY_REFUNDED"


@dataclass(frozen=True)
class Charge:
    """A single charge authorized against Meridian Pay.

    ``refunded_cents`` tracks cumulative refunds so the gateway client can
    validate that a new refund does not exceed the remaining balance.
    """

    charge_id: str
    amount_cents: int
    currency: str
    status: ChargeStatus
    refunded_cents: int = 0

    def refundable_cents(self) -> int:
        """Return how much of this charge has not yet been refunded."""
        return self.amount_cents - self.refunded_cents


@dataclass(frozen=True)
class WebhookEvent:
    """A parsed, signature-verified webhook payload from Meridian Pay."""

    event_id: str
    charge_id: str
    status: ChargeStatus
