import base64
import ipaddress
import json
import logging
import os
import sqlite3
import struct
import time as time_module
import urllib.error
import urllib.request
from datetime import datetime, time, timedelta, timezone
from urllib.parse import urlsplit

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from . import config, db, reports, settings
from .logical_day import logical_day

logger = logging.getLogger("uvicorn.error")

SUBJECT = "https://github.com/tombino104/PersonalOS"
DEFAULT_TIME = "21:00"
DEFAULT_QUOTE_TIME = "08:00"
QUOTES_PLUGIN = "quotes"
LATE_WINDOW = timedelta(hours=3)
MAX_ENDPOINT = 2048
TOKEN_LIFETIME = timedelta(hours=12)
TIMEOUT = 10


class InvalidEndpoint(ValueError):
    pass


class InvalidKeys(ValueError):
    pass


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _unb64(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def _load_key(conn: sqlite3.Connection) -> ec.EllipticCurvePrivateKey:
    stored = settings.get(conn, "push_vapid_private")
    if stored is not None:
        padded = stored + "=" * (-len(stored) % 4)
        return ec.derive_private_key(
            int.from_bytes(base64.urlsafe_b64decode(padded), "big"), ec.SECP256R1()
        )
    key = ec.generate_private_key(ec.SECP256R1())
    settings.put(conn, "push_vapid_private", _b64(key.private_numbers().private_value.to_bytes(32, "big")))
    return key


def public_key(conn: sqlite3.Connection) -> str:
    point = _load_key(conn).public_key().public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
    )
    return _b64(point)


def _authorization(conn: sqlite3.Connection, endpoint: str, now: datetime) -> str:
    parts = urlsplit(endpoint)
    claims = {
        "aud": f"{parts.scheme}://{parts.netloc}",
        "exp": int((now + TOKEN_LIFETIME).timestamp()),
        "sub": SUBJECT,
    }
    signing_input = (
        _b64(json.dumps({"typ": "JWT", "alg": "ES256"}, separators=(",", ":")).encode())
        + "."
        + _b64(json.dumps(claims, separators=(",", ":")).encode())
    )
    key = _load_key(conn)
    r, s = decode_dss_signature(key.sign(signing_input.encode("ascii"), ec.ECDSA(hashes.SHA256())))
    token = signing_input + "." + _b64(r.to_bytes(32, "big") + s.to_bytes(32, "big"))
    return f"vapid t={token}, k={public_key(conn)}"


def validate_endpoint(endpoint: str) -> str:
    if len(endpoint) > MAX_ENDPOINT:
        raise InvalidEndpoint("the endpoint is too long")
    parts = urlsplit(endpoint)
    host = parts.hostname
    if parts.scheme != "https" or not host or parts.username or parts.password:
        raise InvalidEndpoint("the endpoint must be an https address")
    if host == "localhost" or host.endswith(".localhost"):
        raise InvalidEndpoint("the endpoint must be a public push service")
    try:
        ipaddress.ip_address(host)
    except ValueError:
        return endpoint
    raise InvalidEndpoint("the endpoint must be a public push service")


def validate_keys(p256dh: str, auth: str) -> None:
    try:
        point = _unb64(p256dh)
        secret = _unb64(auth)
        if len(point) != 65 or len(secret) != 16:
            raise ValueError
        ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), point)
    except ValueError:
        raise InvalidKeys("the device keys are not valid") from None


def subscribe(
    conn: sqlite3.Connection,
    endpoint: str,
    now: datetime,
    keys: tuple[str, str] | None = None,
) -> None:
    validate_endpoint(endpoint)
    p256dh, auth = keys if keys else (None, None)
    if keys:
        validate_keys(p256dh, auth)
    with conn:
        conn.execute(
            "INSERT INTO push_subscriptions (endpoint, created_at, p256dh, auth) VALUES (?, ?, ?, ?) "
            "ON CONFLICT (endpoint) DO UPDATE SET p256dh = COALESCE(excluded.p256dh, p256dh), "
            "auth = COALESCE(excluded.auth, auth)",
            (endpoint, now.astimezone(timezone.utc).isoformat(timespec="seconds"), p256dh, auth),
        )


def unsubscribe(conn: sqlite3.Connection, endpoint: str) -> None:
    with conn:
        conn.execute("DELETE FROM push_subscriptions WHERE endpoint = ?", (endpoint,))


def device_count(conn: sqlite3.Connection) -> int:
    return conn.execute("SELECT COUNT(*) AS n FROM push_subscriptions").fetchone()["n"]


def encrypt(
    plaintext: bytes,
    p256dh: str,
    auth: str,
    *,
    salt: bytes | None = None,
    sender: ec.EllipticCurvePrivateKey | None = None,
) -> bytes:
    receiver = _unb64(p256dh)
    sender = sender or ec.generate_private_key(ec.SECP256R1())
    sender_point = sender.public_key().public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
    )
    salt = salt or os.urandom(16)
    secret = sender.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), receiver))
    key_material = HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=_unb64(auth),
        info=b"WebPush: info\x00" + receiver + sender_point,
    ).derive(secret)
    content_key = HKDF(
        algorithm=hashes.SHA256(), length=16, salt=salt, info=b"Content-Encoding: aes128gcm\x00"
    ).derive(key_material)
    nonce = HKDF(
        algorithm=hashes.SHA256(), length=12, salt=salt, info=b"Content-Encoding: nonce\x00"
    ).derive(key_material)
    record = AESGCM(content_key).encrypt(nonce, plaintext + b"\x02", None)
    return salt + struct.pack(">IB", 4096, len(sender_point)) + sender_point + record


def _post(endpoint: str, authorization: str, body: bytes | None = None) -> int:
    headers = {"Authorization": authorization, "TTL": "7200", "Urgency": "high"}
    if body:
        headers.update({"Content-Encoding": "aes128gcm", "Content-Type": "application/octet-stream"})
    request = urllib.request.Request(
        endpoint, data=body or b"", method="POST", headers={**headers, "Content-Length": str(len(body or b""))}
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            return response.status
    except urllib.error.HTTPError as error:
        detail = error.read(200).decode("utf-8", "replace")
        logger.warning("the push service answered %s for %s: %s", error.code, urlsplit(endpoint).netloc, detail)
        return error.code


NOT_REACHED = 0
NO_KEYS = -1


def send_each(conn: sqlite3.Connection, now: datetime, message: dict | None = None) -> list[int]:
    results = []
    for device in conn.execute("SELECT endpoint, p256dh, auth FROM push_subscriptions").fetchall():
        endpoint = device["endpoint"]
        body = None
        if message is not None:
            if device["p256dh"] is None or device["auth"] is None:
                results.append(NO_KEYS)
                continue
            body = encrypt(json.dumps(message).encode(), device["p256dh"], device["auth"])
        try:
            status = _post(endpoint, _authorization(conn, endpoint, now), body)
        except Exception:
            logger.exception("a push notification could not be sent")
            results.append(NOT_REACHED)
            continue
        if status in (404, 410):
            unsubscribe(conn, endpoint)
        results.append(status)
    return results


def send_later(delay: float, message: dict | None) -> None:
    time_module.sleep(delay)
    conn = db.connect(config.db_path())
    try:
        send_each(conn, datetime.now(timezone.utc), message)
    except Exception:
        logger.exception("the delayed test notification failed")
    finally:
        conn.close()


def send_all(conn: sqlite3.Connection, now: datetime, message: dict | None = None) -> int:
    return sum(1 for status in send_each(conn, now, message) if 200 <= status < 300)


def reminder(conn: sqlite3.Connection) -> dict:
    return {
        "enabled": bool(settings.get(conn, "reminder_enabled", False)),
        "time": settings.get(conn, "reminder_time", DEFAULT_TIME),
    }


def _report_completed(conn: sqlite3.Connection, day) -> bool:
    for row in conn.execute("SELECT id FROM users"):
        report_id = reports.report_id_for_day(conn, row["id"], day)
        if report_id is None:
            continue
        done = conn.execute("SELECT completed_at FROM reports WHERE id = ?", (report_id,)).fetchone()
        if done["completed_at"] is not None:
            return True
    return False


def run_reminder(conn: sqlite3.Connection, now: datetime) -> int | None:
    config = reminder(conn)
    if not config["enabled"]:
        return None
    rules = settings.day_rules(conn)
    local = now.astimezone(rules.zone)
    due = datetime.combine(local.date(), time.fromisoformat(config["time"]), tzinfo=rules.zone)
    if local < due or local - due > LATE_WINDOW:
        return None
    today = local.date().isoformat()
    if settings.get(conn, "last_reminder_date") == today:
        return None
    settings.put(conn, "last_reminder_date", today)
    if _report_completed(conn, logical_day(now, rules)):
        return 0
    return send_all(conn, now)


def quote(conn: sqlite3.Connection) -> dict:
    return {
        "enabled": bool(settings.get(conn, "quote_enabled", False)),
        "time": settings.get(conn, "quote_time", DEFAULT_QUOTE_TIME),
    }


def run_quote(conn: sqlite3.Connection, now: datetime, plugin_active: bool) -> int | None:
    config = quote(conn)
    if not config["enabled"] or not plugin_active:
        return None
    rules = settings.day_rules(conn)
    local = now.astimezone(rules.zone)
    due = datetime.combine(local.date(), time.fromisoformat(config["time"]), tzinfo=rules.zone)
    if local < due or local - due > LATE_WINDOW:
        return None
    today = local.date().isoformat()
    if settings.get(conn, "last_quote_date") == today:
        return None
    settings.put(conn, "last_quote_date", today)
    return send_all(conn, now, {"kind": "quote"})
