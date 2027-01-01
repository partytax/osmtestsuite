import base64
import hashlib
import hmac
import json
import secrets


SCRYPT_N = 2**14
SCRYPT_R = 8
SCRYPT_P = 1


def _b64encode(value):
    return base64.urlsafe_b64encode(value).decode("ascii").rstrip("=")


def _b64decode(value):
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def hash_password(password):
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=SCRYPT_N,
        r=SCRYPT_R,
        p=SCRYPT_P,
    )
    return f"scrypt${SCRYPT_N}${SCRYPT_R}${SCRYPT_P}${_b64encode(salt)}${_b64encode(digest)}"


def verify_password(password, encoded):
    try:
        algorithm, n, r, p, salt, expected = encoded.split("$")
        if algorithm != "scrypt":
            return False
        actual = hashlib.scrypt(
            password.encode("utf-8"),
            salt=_b64decode(salt),
            n=int(n),
            r=int(r),
            p=int(p),
        )
        return hmac.compare_digest(actual, _b64decode(expected))
    except (ValueError, TypeError):
        return False


def hash_invite_code(code):
    # Invite codes are random, high-entropy secrets, so a fast hash is enough.
    return hashlib.sha256(code.encode("utf-8")).hexdigest()


def encode_session(session, secret):
    payload = _b64encode(
        json.dumps(session, separators=(",", ":"), ensure_ascii=True).encode("ascii")
    ).encode("ascii")
    signature = _b64encode(
        hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).digest()
    )
    return payload.decode("ascii") + "." + signature


def decode_session(value, secret):
    try:
        if not isinstance(value, str) or "." not in value:
            return {}
        payload, signature = value.rsplit(".", 1)
        expected = _b64encode(
            hmac.new(
                secret.encode("utf-8"), payload.encode("ascii"), hashlib.sha256
            ).digest()
        )
        if not hmac.compare_digest(signature, expected):
            return {}
        session = json.loads(_b64decode(payload))
        return session if isinstance(session, dict) else {}
    except (ValueError, TypeError, UnicodeError):
        return {}
