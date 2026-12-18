"""Confirmation and removal tokens (SPEC-010 FR-W5, FR-W7).

Each token is a bearer capability: 32 random bytes from ``secrets.token_urlsafe`` (43 URL-safe
characters). Only its SHA-256 is stored, so a database read never yields a working link; the
raw token exists only in the worker's memory while the email is built. Logs never carry it.
"""

import base64
import hashlib
import hmac
import re
import secrets
from uuid import UUID

TOKEN_BYTES = 32
TOKEN_PATTERN = re.compile(r"^[A-Za-z0-9_-]{43}$")


def new_token() -> str:
    return secrets.token_urlsafe(TOKEN_BYTES)


def derived_token(key: str, purpose: str, registration_id: UUID) -> str:
    """A token that is the same on every retry for one registration (review M1).

    A retried email must carry the link the first attempt carried: the provider treats a
    reused idempotency key with a different body as a duplicate, and a fresh token would
    replace the hash of the link the person actually received. HMAC-SHA-256 under a server
    key is unguessable without the key and has the same 43-character shape as ``new_token``.
    """
    digest = hmac.new(key.encode(), f"{purpose}:{registration_id}".encode(), hashlib.sha256)
    return base64.urlsafe_b64encode(digest.digest()).rstrip(b"=").decode()


def is_token(value: str) -> bool:
    return TOKEN_PATTERN.fullmatch(value) is not None


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()
