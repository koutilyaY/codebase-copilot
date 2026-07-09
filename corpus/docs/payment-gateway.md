# Payment Gateway

The payment gateway client wraps all outbound calls to the (fictional)
external payment processor "Meridian Pay". It is the only component allowed
to make network calls to Meridian; every other service goes through it.

## Authorization flow

To authorize a charge, the client sends the order total, currency, and a
client-supplied idempotency key to Meridian's `/v1/charges` endpoint. The
idempotency key is derived from the order's own idempotency key so that a
retried authorization request is guaranteed to be treated as the same
attempt by Meridian, even if our own process crashes and retries from
scratch.

## Retry policy

The client retries a charge authorization up to 3 times on connection
errors or 5xx responses, using exponential backoff starting at 200ms and
doubling each attempt. It does **not** retry on 4xx responses, since those
indicate the request itself was invalid (bad card, insufficient funds,
etc.) and retrying would not help.

## Webhooks

Meridian sends an asynchronous webhook when a charge's final status is
determined, which matters for charges that were initially pending. Every
webhook payload is signed with an HMAC-SHA256 signature in the
`X-Meridian-Signature` header, and the payment gateway client verifies this
signature against a shared secret before processing the payload. Webhooks
with an invalid signature are rejected with a 401 and never processed,
which prevents an attacker from forging a "payment succeeded" event.

## Refunds

Refunds are only issued against a `CONFIRMED` order and always go through
the payment gateway client's `refund` method, which requires the original
charge id returned at authorization time. Partial refunds are supported;
the gateway client validates that the refund amount does not exceed the
remaining refundable balance on the original charge.

## Related source

See `src/payments/client.py` for the authorization, retry, and refund
logic, `src/payments/models.py` for the charge and refund data models, and
`src/payments/webhook.py` for signature verification of incoming webhooks.
