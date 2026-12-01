"""Time-based one-time passwords (RFC 6238), compatible with Google Authenticator,
Authy, 1Password, and similar apps. Standard library only."""
import base64
import hashlib
import hmac
import secrets
import struct
import time
from urllib.parse import quote


def new_secret():
    return base64.b32encode(secrets.token_bytes(20)).decode().rstrip("=")


def _code_at(secret, counter):
    key = base64.b32decode(secret + "=" * (-len(secret) % 8))
    digest = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    number = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
    return f"{number % 10**6:06d}"


def verify(secret, code, window=1):
    """Accepts the current 30-second code and one on either side, for clock drift."""
    now = int(time.time()) // 30
    return any(hmac.compare_digest(_code_at(secret, now + d), code) for d in range(-window, window + 1))


def provisioning_uri(secret, username):
    return f"otpauth://totp/MYY:{quote(username)}?secret={secret}&issuer=MYY"
