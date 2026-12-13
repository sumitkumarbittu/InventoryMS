"""Password hashes for administrator-provisioned accounts."""

from hashlib import pbkdf2_hmac
from hmac import compare_digest
from secrets import token_bytes

ITERATIONS = 600_000
MIN_LENGTH = 12
MAX_LENGTH = 256


def hash_password(password: str, salt: bytes) -> bytes:
    return pbkdf2_hmac("sha256", password.encode(), salt, ITERATIONS)


def new_password(password: str) -> tuple[bytes, bytes]:
    if not MIN_LENGTH <= len(password) <= MAX_LENGTH:
        raise ValueError(f"Password must contain {MIN_LENGTH} to {MAX_LENGTH} characters")
    salt = token_bytes(16)
    return salt, hash_password(password, salt)


def verify_password(password: str, salt: bytes, expected: bytes) -> bool:
    return compare_digest(hash_password(password, salt), expected)
