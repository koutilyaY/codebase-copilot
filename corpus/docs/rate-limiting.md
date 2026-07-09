# Rate Limiting Policy

All public endpoints are protected by a token bucket rate limiter, applied
per authenticated account (or per IP address for unauthenticated requests
such as the refresh endpoint).

## Bucket parameters

The default bucket holds 60 tokens and refills at 1 token per second, which
allows a sustained rate of 60 requests per minute with the ability to burst
up to 60 requests instantly if the bucket is full. The refresh endpoint
uses a stricter bucket: 5 tokens, refilling at 1 token per 12 seconds.

## Behavior on exhaustion

When a request arrives and the bucket has fewer than 1 token available, the
rate limiter rejects the request with a 429 status code and a
`Retry-After` header indicating the number of seconds until at least one
token will be available. The request is rejected before it reaches the auth
middleware or any handler, so exhausted clients cannot consume any further
server resources.

## Per-endpoint overrides

Individual endpoints may declare a stricter bucket than the default. The
order creation endpoint (`POST /orders`) uses a bucket of 20 tokens
refilling at 1 token per 3 seconds, reflecting that order creation is more
expensive to process than a typical read endpoint.

## Distributed considerations

The token bucket state is currently held in-process, which means rate
limits are enforced per application instance rather than globally across a
fleet. This is a known simplification: the production upgrade path is to
move bucket state into a shared store such as Redis so that limits are
enforced consistently regardless of which instance handles a given request.

## Related source

See `src/common/rate_limiter.py` for the token bucket implementation.
