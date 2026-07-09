"""Runtime configuration for the sample platform (not the Copilot service).

This mirrors the environment-variable-driven configuration style described
in ``corpus/docs/deployment-guide.md``, scoped down to the handful of
settings the sample order/payment/auth code actually needs.
"""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class PlatformConfig:
    """Immutable configuration snapshot read once at process startup."""

    tax_rate: float
    free_shipping_threshold_cents: int
    flat_shipping_fee_cents: int
    meridian_signing_secret: str
    jwt_signing_key: str
    jwt_expiry_seconds: int


def load_config() -> PlatformConfig:
    """Build a ``PlatformConfig`` from environment variables with defaults.

    Every value has a sane local-development default so the sample app
    never requires secrets to be present in order to run its tests.
    """
    return PlatformConfig(
        tax_rate=float(os.environ.get("SAMPLE_TAX_RATE", "0.085")),
        free_shipping_threshold_cents=int(
            os.environ.get("SAMPLE_FREE_SHIPPING_THRESHOLD_CENTS", "5000")
        ),
        flat_shipping_fee_cents=int(os.environ.get("SAMPLE_FLAT_SHIPPING_FEE_CENTS", "499")),
        meridian_signing_secret=os.environ.get("SAMPLE_MERIDIAN_SECRET", "test-secret"),
        jwt_signing_key=os.environ.get("SAMPLE_JWT_SIGNING_KEY", "test-signing-key"),
        jwt_expiry_seconds=int(os.environ.get("SAMPLE_JWT_EXPIRY_SECONDS", "3600")),
    )
