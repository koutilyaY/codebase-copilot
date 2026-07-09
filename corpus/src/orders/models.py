"""Data models for the order service.

See ``corpus/docs/order-service.md`` for the state machine these models
implement and ``corpus/docs/database-schema.md`` for the conceptual schema.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class OrderStatus(str, Enum):
    """The four states an order can be in.

    Transitions are enforced in ``OrderService``, not here: this is a plain
    data model with no behavior of its own.
    """

    PENDING = "PENDING"
    AUTHORIZED = "AUTHORIZED"
    CONFIRMED = "CONFIRMED"
    CANCELLED = "CANCELLED"


@dataclass(frozen=True)
class OrderItem:
    """A single line item on an order."""

    sku: str
    quantity: int
    unit_price_cents: int

    def line_total_cents(self) -> int:
        """Return quantity * unit_price_cents for this line item."""
        return self.quantity * self.unit_price_cents


@dataclass
class Order:
    """An order and its computed totals.

    ``payment_reference`` holds the charge id returned by the payment
    gateway once a charge is authorized; it is ``None`` until then.
    """

    id: str
    idempotency_key: str
    account_id: str
    items: list[OrderItem]
    status: OrderStatus = OrderStatus.PENDING
    subtotal_cents: int = 0
    tax_cents: int = 0
    shipping_cents: int = 0
    total_cents: int = 0
    payment_reference: str | None = field(default=None)
