# Testing Strategy

This document describes how the sample platform's own components (not the
Codebase Copilot service itself) are tested, for the benefit of anyone
reading `corpus/src/` as example code.

## Unit tests

Each service is tested against the in-memory implementation of its
persistence interface. `OrderRepository` and the payment gateway's HTTP
client both have fake implementations used only in tests, so unit tests
never make a real network call and never touch a real database.

## Idempotency tests

Because double-charging a customer is treated as a Sev-1 incident, the
order service's idempotency behavior is tested explicitly: creating the
same order twice with the same `idempotency_key` is asserted to return the
identical order id both times, and to result in exactly one call to the
payment gateway's authorize method, not two.

## Contract tests for the payment gateway

The payment gateway client is tested against a set of recorded fixture
responses that mirror Meridian Pay's documented API contract, including
the 4xx-does-not-retry and 5xx-does-retry distinction described in the
payment gateway documentation. This catches regressions where a future
change accidentally starts retrying non-retryable errors.

## Rate limiter tests

The token bucket implementation is tested with a fake clock rather than
real `time.sleep` calls, so refill behavior can be asserted deterministically
without making the test suite slow or flaky.

## What is intentionally not covered here

Load testing, chaos testing, and multi-instance rate limiter consistency
are out of scope for this sample platform's own test suite; they would be
necessary for a real production deployment but add nothing to this
corpus's purpose as example material for the Codebase Copilot service.
