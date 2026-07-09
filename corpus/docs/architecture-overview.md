# Architecture Overview

This document describes the high-level architecture of the sample e-commerce
platform used throughout this corpus. The platform is intentionally small but
structurally realistic: it has an order service, a payment gateway client, an
authentication layer, and a rate limiting policy that sits in front of all
public endpoints.

## Services

The platform is composed of four cooperating components:

- **Order Service** (`src/orders/`) accepts new orders, validates line items,
  computes totals, and persists orders through a repository interface.
- **Payment Gateway Client** (`src/payments/`) wraps calls to an external
  payment processor, handling retries, idempotency keys, and webhook
  verification.
- **Auth Middleware** (`src/auth/`) verifies bearer tokens on every incoming
  request and attaches the resolved principal to the request context.
- **Rate Limiter** (`src/common/rate_limiter.py`) enforces per-client request
  budgets using a token bucket algorithm shared across all endpoints.

## Request lifecycle

A typical "create order" request flows through the system as follows: the
request first passes through the rate limiter, then the auth middleware
resolves the caller's identity from the bearer token, then the order service
validates the payload and computes a total, and finally the payment gateway
client is invoked to authorize a charge before the order is persisted.

## Data flow

Orders and payments are stored independently. The order service owns the
`orders` table and never writes directly to payment records; instead it
records a `payment_reference` returned by the payment gateway client. This
keeps the two subsystems loosely coupled and lets the payment gateway be
swapped without touching order storage.

## Why this corpus exists

This architecture overview, together with the other documents in this
directory and the source files in `src/`, forms a small but coherent system
that a retrieval-augmented question answering pipeline can be tested against
with verifiable ground truth: every claim made by the system under test can
be checked against an actual file and an actual line range in this repository.
