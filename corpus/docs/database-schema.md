# Database Schema

The sample platform uses two logical tables, described here at the level of
detail needed to understand the order and payment services. This document
describes the schema conceptually; no live database is bundled with this
corpus since the order and payment repositories used in tests are in-memory
implementations of the same interfaces.

## orders table

Each row represents one order and has the following columns: `id` (UUID,
primary key), `idempotency_key` (string, unique, used to deduplicate
retried creation requests), `account_id` (the owning account), `status`
(one of `PENDING`, `AUTHORIZED`, `CONFIRMED`, `CANCELLED`), `subtotal_cents`,
`tax_cents`, `shipping_cents`, `total_cents`, `payment_reference` (nullable
foreign key into the payment gateway's charge id, not a local table), and
`created_at`.

## order_items table

Each row represents one line item on an order: `order_id` (foreign key),
`sku`, `quantity`, and `unit_price_cents`. An order must have at least one
item; the order service rejects an order with an empty item list before it
ever reaches the repository layer.

## Indexing

The `orders` table has a unique index on `idempotency_key` so the
idempotency check described in the order service documentation is enforced
at the storage layer as well as in application code, giving defense in
depth against duplicate orders under concurrent retries.

## Migration policy

Schema changes are additive-only in normal operation: new nullable columns
may be added freely, but existing columns are never renamed or removed in
the same release that stops writing to them, to keep rolling deploys safe
during the window where old and new application versions run side by side.
