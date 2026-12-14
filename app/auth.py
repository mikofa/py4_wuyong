"""Password hashing and the key that signs the session cookie."""

import hashlib
import hmac
import os
import secrets

PBKDF2_ITERATIONS = 200_000
PBKDF2_ALGORITHM = "sha256"


def hash_password(password: str) -> str:
    """Return a salted PBKDF2 hash; the plain password is never stored."""
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        PBKDF2_ALGORITHM,
        password.encode("utf-8"),
        bytes.fromhex(salt),
        PBKDF2_ITERATIONS,
    )
    return f"pbkdf2_{PBKDF2_ALGORITHM}${PBKDF2_ITERATIONS}${salt}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    """Check a password against the stored hash, in constant time."""
    try:
        scheme, iterations, salt, digest = stored.split("$")
    except ValueError:
        return False
    if scheme != f"pbkdf2_{PBKDF2_ALGORITHM}":
        return False
    candidate = hashlib.pbkdf2_hmac(
        PBKDF2_ALGORITHM,
        password.encode("utf-8"),
        bytes.fromhex(salt),
        int(iterations),
    )
    return hmac.compare_digest(candidate.hex(), digest)


def session_secret() -> str:
    """The key that signs the session cookie.

    It comes from the SECRET_KEY environment variable. When the variable is not
    set, for example on a fresh clone, a random key is generated for this
    process, so no secret value ever lives in the repository.
    """
    return os.environ.get("SECRET_KEY") or secrets.token_hex(32)
