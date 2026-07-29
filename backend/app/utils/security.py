"""API-key generation and hashing helpers.

We never store a raw key — only a SHA-256 hash of it.
The raw key is shown to the caller exactly once, at creation.

SHA-256 (rather than a slow password hash like bcrypt) is used: API keys
are high-entropy random tokens, not user-chosen passwords, so they aren't
brute-forceable and we want auth lookups to stay a single fast indexed hit.
"""

import hashlib
import secrets

# Human-recognisable prefix so keys are obviously "ours" in logs and UIs.
KEY_PREFIX = "lm_"
# How many characters of the key we store in cleartext for identification.
PREFIX_LEN = 12


def hash_api_key(raw_key: str) -> str:
    """Return the hex SHA-256 digest of a raw key, used for storage and lookup."""
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()


def generate_api_key() -> tuple[str, str, str]:
    """Mint a new API key.

    Returns ``(raw_key, prefix, key_hash)``:
      - ``raw_key``  — the full secret, returned to the caller once and never stored.
      - ``prefix``   — first ``PREFIX_LEN`` chars, stored cleartext for UI display.
      - ``key_hash`` — SHA-256 of the raw key, the only form we persist.
    """
    raw_key = KEY_PREFIX + secrets.token_urlsafe(32)
    prefix = raw_key[:PREFIX_LEN]
    return raw_key, prefix, hash_api_key(raw_key)
