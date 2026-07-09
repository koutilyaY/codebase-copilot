"""Client for the (fictional) Meridian Pay payment processor.

This is the only component in the sample platform allowed to make network
calls to Meridian; see ``corpus/docs/payment-gateway.md`` for the full
authorization, retry, and refund policy this implements.
"""

from __future__ import annotations

import time
import uuid
from typing import Protocol

from corpus.src.common.errors import PaymentDeclinedError, PaymentGatewayUnavailableError
from corpus.src.payments.models import Charge, ChargeStatus

MAX_RETRY_ATTEMPTS = 3
INITIAL_BACKOFF_SECONDS = 0.2


class MeridianTransport(Protocol):
    """The narrow HTTP surface the client needs from Meridian Pay.

    Production code implements this against ``requests`` or ``httpx``;
    tests implement it with an in-memory fake so no network call is ever
    made from the test suite.
    """

    def post_charge(self, idempotency_key: str, amount_cents: int, currency: str) -> dict:
        ...

    def post_refund(self, charge_id: str, amount_cents: int) -> dict:
        ...


class PaymentGatewayClient:
    """Authorizes charges and issues refunds against Meridian Pay.

    Retries up to ``MAX_RETRY_ATTEMPTS`` times on connection errors or 5xx
    responses with exponential backoff starting at
    ``INITIAL_BACKOFF_SECONDS`` and doubling each attempt. 4xx responses are
    never retried, since they indicate the request itself was invalid.
    """

    def __init__(self, transport: MeridianTransport, sleep=time.sleep) -> None:
        self._transport = transport
        self._sleep = sleep

    def authorize(self, order_idempotency_key: str, amount_cents: int, currency: str) -> Charge:
        """Authorize a charge for ``amount_cents``, retrying on transient errors.

        The Meridian idempotency key is derived from the order's own key so
        that a retried authorization is treated as the same attempt even
        across a process crash and restart.
        """
        meridian_key = f"order:{order_idempotency_key}"
        backoff = INITIAL_BACKOFF_SECONDS
        last_error: Exception | None = None

        for attempt in range(MAX_RETRY_ATTEMPTS):
            try:
                response = self._transport.post_charge(meridian_key, amount_cents, currency)
            except ConnectionError as exc:
                last_error = exc
                if attempt < MAX_RETRY_ATTEMPTS - 1:
                    self._sleep(backoff)
                    backoff *= 2
                continue

            status_code = response.get("status_code", 200)
            if status_code >= 500:
                last_error = PaymentGatewayUnavailableError(
                    f"Meridian returned {status_code}"
                )
                if attempt < MAX_RETRY_ATTEMPTS - 1:
                    self._sleep(backoff)
                    backoff *= 2
                continue
            if status_code >= 400:
                raise PaymentDeclinedError(response.get("message", "charge declined"))

            return Charge(
                charge_id=response["charge_id"],
                amount_cents=amount_cents,
                currency=currency,
                status=ChargeStatus.AUTHORIZED,
            )

        raise PaymentGatewayUnavailableError(
            f"Meridian unreachable after {MAX_RETRY_ATTEMPTS} attempts"
        ) from last_error

    def refund(self, charge: Charge, amount_cents: int) -> Charge:
        """Issue a refund against ``charge`` for ``amount_cents``.

        Raises ``ValueError`` if ``amount_cents`` exceeds the charge's
        remaining refundable balance.
        """
        if amount_cents > charge.refundable_cents():
            raise ValueError(
                f"refund of {amount_cents} exceeds refundable balance "
                f"{charge.refundable_cents()} on charge {charge.charge_id}"
            )
        self._transport.post_refund(charge.charge_id, amount_cents)
        new_refunded = charge.refunded_cents + amount_cents
        status = (
            ChargeStatus.REFUNDED
            if new_refunded == charge.amount_cents
            else ChargeStatus.PARTIALLY_REFUNDED
        )
        return Charge(
            charge_id=charge.charge_id,
            amount_cents=charge.amount_cents,
            currency=charge.currency,
            status=status,
            refunded_cents=new_refunded,
        )


def new_idempotency_key() -> str:
    """Generate a fresh client-side idempotency key for a new order."""
    return str(uuid.uuid4())
