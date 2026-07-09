# Authentication and Authorization

Every request to a public endpoint must carry a bearer token in the
`Authorization` header. The auth middleware is responsible for validating
this token and resolving it to a `Principal` before any handler runs.

## Token format

Tokens are signed JSON Web Tokens (JWTs) using HS256. The payload carries
`sub` (the account id), `scope` (a space-separated list of granted scopes),
and `exp` (expiry as a Unix timestamp). Tokens are issued with a 1-hour
expiry by default.

## Validation steps

The middleware performs four checks, in this order, and short-circuits with
a 401 on the first failure: the token must be present and well-formed, the
signature must verify against the configured signing key, the token must
not be expired, and the `sub` claim must resolve to a known, non-suspended
account. Only after all four checks pass is a `Principal` attached to the
request context for downstream handlers to use.

## Scopes

Scopes gate access to specific operations. `orders:write` is required to
create or cancel an order. `orders:read` is required to view an order.
`payments:refund` is required to issue a refund. A missing scope results in
a 403, which is distinct from the 401 returned for an invalid or missing
token -- this distinction matters for client error handling, since a 401
means "re-authenticate" while a 403 means "this account cannot do that".

## Token refresh

Access tokens are short-lived on purpose. Clients hold a separate,
longer-lived refresh token and exchange it for a new access token when the
current one is close to expiring. The refresh endpoint itself is exempt
from the normal auth middleware but is protected by a stricter rate limit,
since it is a higher-value target for abuse.

## Related source

The middleware implementation lives in `src/auth/middleware.py` and the
token encoding/decoding helpers live in `src/auth/tokens.py`.
