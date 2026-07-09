"""Shared exception types used across the order and payment services."""

from __future__ import annotations


class DomainError(Exception):
    """Base class for all domain-level errors raised by the sample app."""


class PaymentDeclinedError(DomainError):
    """Raised when the payment gateway explicitly declines a charge.

    This is distinct from a timeout or an outage: a decline means Meridian
    Pay processed the request and rejected it (insufficient funds, invalid
    card, etc.), so retrying with the same payment method will not help.
    """


class PaymentGatewayUnavailableError(DomainError):
    """Raised when the payment gateway cannot be reached after retries.

    The order service treats this the same as a decline for the purpose of
    leaving the order in ``PENDING``, but callers may want to present a
    different message to the end user ("try again shortly" vs. "use a
    different card").
    """


class InvalidWebhookSignatureError(DomainError):
    """Raised when an incoming webhook's HMAC signature does not verify."""


class DuplicateOrderError(DomainError):
    """Raised if a repository-level uniqueness check on idempotency_key fails.

    In normal operation the order service checks for an existing order
    before doing any payment work, so this should only fire under a race
    between two concurrent requests carrying the same idempotency key.
    """
