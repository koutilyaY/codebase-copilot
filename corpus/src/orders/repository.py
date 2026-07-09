"""Persistence interface for orders, plus an in-memory implementation.

The real deployment would back this with the ``orders`` table described in
``corpus/docs/database-schema.md``; the in-memory implementation here exists
so the order service can be unit tested (see
``corpus/docs/testing-strategy.md``) without a real database.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from corpus.src.orders.models import Order


class OrderRepository(ABC):
    """Storage interface the order service depends on.

    Implementations must enforce uniqueness of ``idempotency_key`` so that
    the order service's idempotency guarantee holds even under concurrent
    requests, not just sequential ones.
    """

    @abstractmethod
    def get_by_idempotency_key(self, idempotency_key: str) -> Order | None:
        """Return the existing order for this key, or None if absent."""

    @abstractmethod
    def save(self, order: Order) -> None:
        """Persist or update an order."""

    @abstractmethod
    def get(self, order_id: str) -> Order | None:
        """Return an order by id, or None if it does not exist."""


class InMemoryOrderRepository(OrderRepository):
    """A dict-backed ``OrderRepository`` used in tests and local dev."""

    def __init__(self) -> None:
        self._by_id: dict[str, Order] = {}
        self._by_idempotency_key: dict[str, str] = {}

    def get_by_idempotency_key(self, idempotency_key: str) -> Order | None:
        order_id = self._by_idempotency_key.get(idempotency_key)
        if order_id is None:
            return None
        return self._by_id.get(order_id)

    def save(self, order: Order) -> None:
        self._by_id[order.id] = order
        self._by_idempotency_key[order.idempotency_key] = order.id

    def get(self, order_id: str) -> Order | None:
        return self._by_id.get(order_id)
