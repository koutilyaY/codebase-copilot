# Order Service

The order service is responsible for accepting new orders, validating their
contents, computing totals, and coordinating with the payment gateway before
persisting a confirmed order.

## Responsibilities

- Validate that every line item references a known SKU and a positive
  quantity.
- Compute the order subtotal, apply a flat 8.5% tax rate, and add a fixed
  $4.99 shipping fee for orders under $50.
- Reject orders whose computed total is zero or negative.
- Call the payment gateway client to authorize a charge for the computed
  total before marking the order as confirmed.
- Persist confirmed orders through `OrderRepository`, which is an interface
  so the storage backend can be swapped in tests.

## Order states

An order moves through exactly four states: `PENDING`, `AUTHORIZED`,
`CONFIRMED`, and `CANCELLED`. An order starts in `PENDING` when it is first
created. It becomes `AUTHORIZED` once the payment gateway approves a charge.
It becomes `CONFIRMED` once the order is durably persisted. An order can move
to `CANCELLED` from `PENDING` or `AUTHORIZED`, but never from `CONFIRMED` --
confirmed orders must be refunded through a separate process, not cancelled.

## Idempotency

Creating an order twice with the same client-supplied `idempotency_key` must
return the original order rather than creating a duplicate. The order
service enforces this by checking the repository for an existing order with
the same key before doing any payment authorization work. This check exists
specifically to prevent double-charging a customer when a client retries a
request after a timeout.

## Error handling

If the payment gateway declines a charge, the order service raises a
`PaymentDeclinedError` and leaves the order in the `PENDING` state so the
caller can retry with a different payment method. If the payment gateway
times out, the order service does not assume the charge failed; it leaves
the order in `PENDING` and relies on the gateway's own idempotency key to
avoid a double charge on retry.

## Related source

The core logic lives in `src/orders/service.py`, the data model in
`src/orders/models.py`, and the persistence interface in
`src/orders/repository.py`.
