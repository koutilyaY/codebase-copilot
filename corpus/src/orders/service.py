"""Core order service: validation, totals, payment authorization, persistence.

See ``corpus/docs/order-service.md`` for the full behavioral spec this
implements, including the order state machine and idempotency guarantee.
"""

from __future__ import annotations

import uuid

from corpus.src.common.errors import PaymentDeclinedError, PaymentGatewayUnavailableError
from corpus.src.orders.models import Order, OrderItem, OrderStatus
from corpus.src.orders.repository import OrderRepository
from corpus.src.payments.client import PaymentGatewayClient

TAX_RATE = 0.085
FREE_SHIPPING_THRESHOLD_CENTS = 5000
FLAT_SHIPPING_FEE_CENTS = 499


def compute_totals(items: list[OrderItem]) -> tuple[int, int, int, int]:
    """Compute (subtotal, tax, shipping, total) in cents for a set of items.

    Applies the flat 8.5% tax rate and a $4.99 shipping fee for orders
    under $50, matching the policy described in the order service
    documentation.
    """
    subtotal = sum(item.line_total_cents() for item in items)
    tax = round(subtotal * TAX_RATE)
    shipping = 0 if subtotal >= FREE_SHIPPING_THRESHOLD_CENTS else FLAT_SHIPPING_FEE_CENTS
    total = subtotal + tax + shipping
    return subtotal, tax, shipping, total


class OrderService:
    """Coordinates validation, payment authorization, and persistence.

    This is the class referenced throughout the docs as owning the "create
    order" workflow: it is the single place that enforces the idempotency
    guarantee and the order state machine.
    """

    def __init__(self, repository: OrderRepository, payment_client: PaymentGatewayClient) -> None:
        self._repository = repository
        self._payment_client = payment_client

    def create_order(
        self,
        account_id: str,
        idempotency_key: str,
        items: list[OrderItem],
        currency: str = "USD",
    ) -> Order:
        """Create and confirm a new order, or return an existing one.

        If an order already exists for ``idempotency_key``, it is returned
        unchanged and no new payment authorization is attempted -- this is
        the mechanism that prevents double-charging a customer on retry.
        """
        existing = self._repository.get_by_idempotency_key(idempotency_key)
        if existing is not None:
            return existing

        if not items:
            raise ValueError("an order must have at least one item")

        subtotal, tax, shipping, total = compute_totals(items)
        if total <= 0:
            raise ValueError("order total must be positive")

        order = Order(
            id=str(uuid.uuid4()),
            idempotency_key=idempotency_key,
            account_id=account_id,
            items=items,
            status=OrderStatus.PENDING,
            subtotal_cents=subtotal,
            tax_cents=tax,
            shipping_cents=shipping,
            total_cents=total,
        )

        try:
            charge = self._payment_client.authorize(idempotency_key, total, currency)
        except (PaymentDeclinedError, PaymentGatewayUnavailableError):
            # Leave the order in PENDING so the caller can retry, either
            # with a different payment method (declined) or the same one
            # once the outage clears (unavailable). We do not persist a
            # partial/failed order here to keep the repository free of
            # orders that never had a chance to succeed.
            raise

        order.status = OrderStatus.AUTHORIZED
        order.payment_reference = charge.charge_id
        order.status = OrderStatus.CONFIRMED
        self._repository.save(order)
        return order

    def cancel_order(self, order_id: str) -> Order:
        """Cancel an order that is still PENDING or AUTHORIZED.

        Raises ``ValueError`` if the order does not exist or is already
        CONFIRMED -- confirmed orders must be refunded instead, never
        cancelled, per the order service's state machine.
        """
        order = self._repository.get(order_id)
        if order is None:
            raise ValueError(f"no such order: {order_id}")
        if order.status == OrderStatus.CONFIRMED:
            raise ValueError("cannot cancel a CONFIRMED order; issue a refund instead")

        order.status = OrderStatus.CANCELLED
        self._repository.save(order)
        return order
