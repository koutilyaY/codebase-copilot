# Incident Response

This document describes how on-call engineers should respond to the two
most common classes of incident in the sample platform: payment gateway
outages and rate limiter misconfiguration.

## Payment gateway outage

If Meridian Pay is unreachable, the payment gateway client's retry policy
will exhaust its 3 attempts within roughly 1.4 seconds (200ms, 400ms, 800ms
backoff) and then raise a `PaymentGatewayUnavailableError`. The order
service treats this the same as a timeout: the order remains `PENDING` and
is not marked as failed, so customers can retry once the outage clears
without needing to re-enter their order. On-call engineers should check the
Meridian status page first, and only escalate to Meridian support if the
outage exceeds 15 minutes.

## Rate limiter misconfiguration

If legitimate traffic is being rejected with 429s at a much lower volume
than the documented 60-requests-per-minute default, check whether a
per-endpoint override was recently deployed with an incorrect bucket size.
The order creation endpoint's stricter bucket (20 tokens, 1 per 3 seconds)
is the most common source of this class of incident, since it is easy to
mistakenly apply an even stricter override intended for the refresh
endpoint.

## Escalation

Any incident that results in customers being double-charged is a Sev-1
regardless of how few customers are affected, and must be escalated
immediately rather than queued for the next business day, because it
directly touches the idempotency guarantees the order and payment services
are built around.

## Postmortems

Every Sev-1 or Sev-2 incident gets a blameless postmortem within 5 business
days, focused on which system-level guarantee (idempotency, signature
verification, rate limiting) was violated or insufficient, rather than on
which individual made a mistake.
