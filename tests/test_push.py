import base64
import json
from datetime import date

import pytest
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature

from app import push, reports, settings
from app.logical_day import DayRules
from tests.conftest import utc

ENDPOINT = "https://web.push.apple.com/abc123"


def decode(part):
    return base64.urlsafe_b64decode(part + "=" * (-len(part) % 4))


@pytest.fixture
def sent(monkeypatch):
    calls = []

    def fake(endpoint, authorization, body=None):
        calls.append((endpoint, authorization, body))
        return 201

    monkeypatch.setattr(push, "_post", fake)
    return calls


@pytest.fixture
def armed(conn):
    settings.put(conn, "timezone", "UTC")
    settings.put(conn, "reminder_enabled", True)
    settings.put(conn, "reminder_time", "21:00")
    push.subscribe(conn, ENDPOINT, utc(2026, 10, 20, 12))
    return conn


def test_the_vapid_key_is_created_once_and_kept(conn):
    first = push.public_key(conn)
    assert push.public_key(conn) == first
    assert len(decode(first)) == 65


def test_the_authorization_is_a_valid_signed_token(conn):
    now = utc(2026, 10, 20, 12)
    header = push._authorization(conn, ENDPOINT, now)
    token, key = header.removeprefix("vapid t=").split(", k=")
    assert key == push.public_key(conn)
    head, claims, signature = token.split(".")
    assert json.loads(decode(head)) == {"typ": "JWT", "alg": "ES256"}
    body = json.loads(decode(claims))
    assert body["aud"] == "https://web.push.apple.com"
    assert body["sub"].startswith("https://")
    assert body["exp"] > now.timestamp()
    raw = decode(signature)
    public = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), decode(key))
    public.verify(
        encode_dss_signature(int.from_bytes(raw[:32], "big"), int.from_bytes(raw[32:], "big")),
        f"{head}.{claims}".encode(),
        ec.ECDSA(hashes.SHA256()),
    )


@pytest.mark.parametrize(
    "endpoint",
    [
        "http://web.push.apple.com/abc",
        "https://localhost/abc",
        "https://127.0.0.1/abc",
        "https://192.168.1.3/abc",
        "https://user:pass@web.push.apple.com/abc",
        "not a url",
        "https://web.push.apple.com/" + "a" * 3000,
    ],
)
def test_only_public_https_endpoints_are_accepted(conn, endpoint):
    with pytest.raises(push.InvalidEndpoint):
        push.subscribe(conn, endpoint, utc(2026, 10, 20, 12))
    assert push.device_count(conn) == 0


def test_subscribing_twice_keeps_one_device(conn):
    push.subscribe(conn, ENDPOINT, utc(2026, 10, 20, 12))
    push.subscribe(conn, ENDPOINT, utc(2026, 10, 21, 12))
    assert push.device_count(conn) == 1
    push.unsubscribe(conn, ENDPOINT)
    assert push.device_count(conn) == 0


def test_nothing_is_sent_when_the_reminder_is_off(armed, sent):
    settings.put(armed, "reminder_enabled", False)
    assert push.run_reminder(armed, utc(2026, 10, 20, 21, 30)) is None
    assert sent == []


def test_nothing_is_sent_before_the_chosen_time(armed, sent):
    assert push.run_reminder(armed, utc(2026, 10, 20, 20, 59)) is None
    assert sent == []


def test_it_is_sent_once_a_day_at_the_chosen_time(armed, sent):
    assert push.run_reminder(armed, utc(2026, 10, 20, 21, 0)) == 1
    assert push.run_reminder(armed, utc(2026, 10, 20, 21, 1)) is None
    assert len(sent) == 1
    assert sent[0][0] == ENDPOINT
    assert push.run_reminder(armed, utc(2026, 10, 21, 21, 5)) == 1
    assert len(sent) == 2


def test_a_reminder_that_is_hours_late_is_dropped(armed, sent):
    assert push.run_reminder(armed, utc(2026, 10, 20, 23, 59)) == 1
    settings.put(armed, "last_reminder_date", None)
    assert push.run_reminder(armed, utc(2026, 10, 21, 0, 30)) is None
    assert len(sent) == 1


def test_the_time_follows_the_configured_timezone(armed, sent):
    settings.put(armed, "timezone", "Europe/Rome")
    assert push.run_reminder(armed, utc(2026, 10, 20, 18, 59)) is None
    assert push.run_reminder(armed, utc(2026, 10, 20, 19, 30)) == 1


def test_a_finished_report_skips_the_reminder(armed, sent, user_id):
    now = utc(2026, 10, 20, 20, 0)
    report_id = reports.open_report(armed, user_id, date(2026, 10, 20), now, DayRules(timezone="UTC"))
    reports.complete_report(armed, report_id, now)
    assert push.run_reminder(armed, utc(2026, 10, 20, 21, 5)) == 0
    assert sent == []
    assert push.run_reminder(armed, utc(2026, 10, 20, 21, 10)) is None


def test_an_unfinished_report_still_gets_the_reminder(armed, sent, user_id):
    now = utc(2026, 10, 20, 20, 0)
    reports.open_report(armed, user_id, date(2026, 10, 20), now, DayRules(timezone="UTC"))
    assert push.run_reminder(armed, utc(2026, 10, 20, 21, 5)) == 1


def test_a_gone_subscription_is_removed(armed, monkeypatch):
    monkeypatch.setattr(push, "_post", lambda endpoint, authorization, body=None: 410)
    assert push.run_reminder(armed, utc(2026, 10, 20, 21, 0)) == 0
    assert push.device_count(armed) == 0


def test_a_failing_push_service_does_not_stop_the_others(armed, monkeypatch):
    push.subscribe(armed, "https://fcm.googleapis.com/def", utc(2026, 10, 20, 12))
    calls = []

    def fake(endpoint, authorization, body=None):
        calls.append(endpoint)
        if endpoint == ENDPOINT:
            raise OSError("unreachable")
        return 201

    monkeypatch.setattr(push, "_post", fake)
    assert push.send_all(armed, utc(2026, 10, 20, 21, 0)) == 1
    assert len(calls) == 2
    assert push.device_count(armed) == 2


def test_the_api_stores_devices_and_settings(client, sent):
    status = client.get("/api/v1/push").json()
    assert len(decode(status["public_key"])) == 65
    assert status["devices"] == 0
    assert client.post("/api/v1/push/subscriptions", json={"endpoint": ENDPOINT}).json() == {"devices": 1}
    assert client.post("/api/v1/push/subscriptions", json={"endpoint": "http://x.test/a"}).status_code == 422
    assert client.post("/api/v1/push/test").json() == {"sent": 1, "failed": []}
    assert client.post("/api/v1/push/subscriptions/remove", json={"endpoint": ENDPOINT}).json() == {"devices": 0}


def test_the_reminder_settings_round_trip(client):
    current = client.get("/api/v1/settings").json()
    assert current["reminder_enabled"] is False
    assert current["reminder_time"] == "21:00"
    changed = client.patch("/api/v1/settings", json={"reminder_enabled": True, "reminder_time": "22:15"})
    assert changed.status_code == 200
    again = client.get("/api/v1/settings").json()
    assert again["reminder_enabled"] is True
    assert again["reminder_time"] == "22:15"
    assert client.patch("/api/v1/settings", json={"reminder_time": "25:99"}).json()["error"]["code"] == "invalid_reminder_time"
    assert "push_vapid_private" not in json.dumps(again)


def test_the_api_needs_a_login(anon_client):
    assert anon_client.get("/api/v1/push").status_code == 401
    assert anon_client.post("/api/v1/push/test").status_code == 401


def test_the_request_has_no_body_and_carries_the_vapid_header():
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer

    seen = {}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            seen["length"] = self.headers.get("Content-Length")
            seen["authorization"] = self.headers.get("Authorization")
            seen["ttl"] = self.headers.get("TTL")
            seen["body"] = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            self.send_response(201)
            self.end_headers()

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.handle_request)
    thread.start()
    try:
        status = push._post(f"http://127.0.0.1:{server.server_port}/push", "vapid t=a.b.c, k=key")
    finally:
        thread.join()
        server.server_close()
    assert status == 201
    assert seen == {"length": "0", "authorization": "vapid t=a.b.c, k=key", "ttl": "7200", "body": b""}


RFC_RECEIVER = "BCVxsr7N_eNgVRqvHtD0zTZsEc6-VV-JvLexhqUzORcxaOzi6-AYWXvTBHm4bjyPjs7Vd8pZGH6SRpkNtoIAiw4"
RFC_AUTH = "BTBZMqHH6r4Tts7J_aSIgg"


def new_device():
    from cryptography.hazmat.primitives import serialization

    private = ec.generate_private_key(ec.SECP256R1())
    point = private.public_key().public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
    )
    return private, push._b64(point), push._b64(b"0123456789abcdef")


def decrypt(body, private, p256dh, auth):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.primitives.kdf.hkdf import HKDF

    salt, sender = body[:16], body[21 : 21 + body[20]]
    secret = private.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), sender))
    receiver = decode(p256dh)
    key_material = HKDF(hashes.SHA256(), 32, decode(auth), b"WebPush: info\x00" + receiver + sender).derive(secret)
    key = HKDF(hashes.SHA256(), 16, salt, b"Content-Encoding: aes128gcm\x00").derive(key_material)
    nonce = HKDF(hashes.SHA256(), 12, salt, b"Content-Encoding: nonce\x00").derive(key_material)
    return AESGCM(key).decrypt(nonce, body[21 + body[20] :], None).removesuffix(b"\x02")


def test_the_encryption_matches_the_rfc_8291_example():
    sender = ec.derive_private_key(
        int.from_bytes(decode("yfWPiYE-n46HLnH0KqZOF1fJJU3MYrct3AELtAQ-oRw"), "big"), ec.SECP256R1()
    )
    body = push.encrypt(
        b"When I grow up, I want to be a watermelon",
        RFC_RECEIVER,
        RFC_AUTH,
        salt=decode("DGv6ra1nlYgDCS1FRnbzlw"),
        sender=sender,
    )
    assert push._b64(body) == (
        "DGv6ra1nlYgDCS1FRnbzlwAAEABBBP4z9KsN6nGRTbVYI_c7VJSPQTBtkgcy27mlmlMoZIIgDll6e3vCYLocInmYWAmS6TlzAC8wEqKK6PBru3jl7A"
        "_yl95bQpu6cVPTpK4Mqgkf1CXztLVBSt2Ks3oZwbuwXPXLWyouBWLVWGNWQexSgSxsj_Qulcy4a-fN"
    )


def test_a_message_can_be_read_back_by_the_device(conn, sent):
    private, p256dh, auth = new_device()
    push.subscribe(conn, ENDPOINT, utc(2026, 10, 20, 12), (p256dh, auth))
    assert push.send_all(conn, utc(2026, 10, 20, 12), {"kind": "quote"}) == 1
    assert json.loads(decrypt(sent[0][2], private, p256dh, auth)) == {"kind": "quote"}


def test_a_message_skips_devices_without_keys(conn, sent):
    push.subscribe(conn, ENDPOINT, utc(2026, 10, 20, 12))
    assert push.send_all(conn, utc(2026, 10, 20, 12), {"kind": "quote"}) == 0
    assert sent == []
    assert push.send_all(conn, utc(2026, 10, 20, 12)) == 1
    assert sent[0][2] is None


def test_keys_are_checked_and_kept(conn):
    _, p256dh, auth = new_device()
    with pytest.raises(push.InvalidKeys):
        push.subscribe(conn, ENDPOINT, utc(2026, 10, 20, 12), ("AAAA", auth))
    with pytest.raises(push.InvalidKeys):
        push.subscribe(conn, ENDPOINT, utc(2026, 10, 20, 12), (p256dh, "AAAA"))
    assert push.device_count(conn) == 0
    push.subscribe(conn, ENDPOINT, utc(2026, 10, 20, 12), (p256dh, auth))
    push.subscribe(conn, ENDPOINT, utc(2026, 10, 21, 12))
    row = conn.execute("SELECT p256dh, auth FROM push_subscriptions").fetchone()
    assert (row["p256dh"], row["auth"]) == (p256dh, auth)


@pytest.fixture
def quoting(conn, sent):
    settings.put(conn, "timezone", "UTC")
    settings.put(conn, "quote_enabled", True)
    settings.put(conn, "quote_time", "08:00")
    _, p256dh, auth = new_device()
    push.subscribe(conn, ENDPOINT, utc(2026, 10, 20, 6), (p256dh, auth))
    return conn


def test_the_quote_is_sent_once_a_day_at_the_chosen_time(quoting, sent):
    assert push.run_quote(quoting, utc(2026, 10, 20, 7, 59), True) is None
    assert push.run_quote(quoting, utc(2026, 10, 20, 8, 0), True) == 1
    assert push.run_quote(quoting, utc(2026, 10, 20, 8, 1), True) is None
    assert push.run_quote(quoting, utc(2026, 10, 21, 8, 5), True) == 1
    assert len(sent) == 2


def test_the_quote_waits_for_the_plugin_and_the_setting(quoting, sent):
    assert push.run_quote(quoting, utc(2026, 10, 20, 8, 0), False) is None
    settings.put(quoting, "quote_enabled", False)
    assert push.run_quote(quoting, utc(2026, 10, 20, 8, 0), True) is None
    assert sent == []


def test_a_quote_that_is_hours_late_is_dropped(quoting, sent):
    assert push.run_quote(quoting, utc(2026, 10, 20, 11, 30), True) is None
    assert sent == []


def test_the_quote_follows_the_configured_timezone(quoting, sent):
    settings.put(quoting, "timezone", "Europe/Rome")
    assert push.run_quote(quoting, utc(2026, 10, 20, 5, 59), True) is None
    assert push.run_quote(quoting, utc(2026, 10, 20, 6, 30), True) == 1


def test_the_quote_and_the_reminder_do_not_block_each_other(quoting, sent):
    settings.put(quoting, "reminder_enabled", True)
    settings.put(quoting, "reminder_time", "21:00")
    assert push.run_quote(quoting, utc(2026, 10, 20, 8, 0), True) == 1
    assert push.run_reminder(quoting, utc(2026, 10, 20, 21, 0)) == 1
    assert [call[2] is not None for call in sent] == [True, False]


def test_the_quote_settings_round_trip(client):
    current = client.get("/api/v1/settings").json()
    assert current["quote_enabled"] is False
    assert current["quote_time"] == "08:00"
    changed = client.patch("/api/v1/settings", json={"quote_enabled": True, "quote_time": "07:30"})
    assert changed.status_code == 200
    again = client.get("/api/v1/settings").json()
    assert (again["quote_enabled"], again["quote_time"]) == (True, "07:30")
    assert client.patch("/api/v1/settings", json={"quote_time": "25:99"}).json()["error"]["code"] == "invalid_quote_time"


def test_the_api_accepts_device_keys(client, sent):
    _, p256dh, auth = new_device()
    body = {"endpoint": ENDPOINT, "keys": {"p256dh": p256dh, "auth": auth}}
    assert client.post("/api/v1/push/subscriptions", json=body).json() == {"devices": 1}
    bad = {"endpoint": ENDPOINT, "keys": {"p256dh": "AAAA", "auth": auth}}
    response = client.post("/api/v1/push/subscriptions", json=bad)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_keys"


def test_each_device_reports_what_the_push_service_answered(conn, monkeypatch):
    statuses = {ENDPOINT: 403, ENDPOINT + "2": 201, ENDPOINT + "3": 0}

    def fake(endpoint, authorization, body=None):
        if statuses[endpoint] == 0:
            raise OSError("unreachable")
        return statuses[endpoint]

    monkeypatch.setattr(push, "_post", fake)
    for endpoint in statuses:
        push.subscribe(conn, endpoint, utc(2026, 10, 20, 12))
    assert push.send_each(conn, utc(2026, 10, 20, 12)) == [403, 201, push.NOT_REACHED]
    assert push.send_each(conn, utc(2026, 10, 20, 12), {"kind": "quote"}) == [push.NO_KEYS] * 3


def test_the_test_endpoint_tells_why_nothing_was_delivered(client, monkeypatch):
    _, p256dh, auth = new_device()
    keys = {"p256dh": p256dh, "auth": auth}
    client.post("/api/v1/push/subscriptions", json={"endpoint": ENDPOINT, "keys": keys})
    bodies = []

    def fake(endpoint, authorization, body=None):
        bodies.append(body)
        return 403

    monkeypatch.setattr(push, "_post", fake)
    assert client.post("/api/v1/push/test").json() == {"sent": 0, "failed": [403]}
    assert client.post("/api/v1/push/test", json={"kind": "quote"}).json() == {"sent": 0, "failed": [403]}
    assert bodies[0] is None and bodies[1] is not None
    assert client.post("/api/v1/push/test", json={"kind": "other"}).status_code == 422


def test_a_delayed_test_is_sent_later_and_the_request_returns_at_once(client, monkeypatch):
    _, p256dh, auth = new_device()
    client.post("/api/v1/push/subscriptions", json={"endpoint": ENDPOINT, "keys": {"p256dh": p256dh, "auth": auth}})
    waited, bodies = [], []
    monkeypatch.setattr(push.time_module, "sleep", waited.append)
    monkeypatch.setattr(push, "_post", lambda endpoint, authorization, body=None: bodies.append(body) or 201)
    answer = client.post("/api/v1/push/test", json={"kind": "quote", "delay": 10})
    assert answer.json() == {"scheduled": 10}
    assert waited == [10] and len(bodies) == 1 and bodies[0] is not None
    assert client.post("/api/v1/push/test", json={"delay": 600}).status_code == 422


def test_pushes_ask_to_be_delivered_at_once():
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer

    seen = {}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            seen["urgency"] = self.headers.get("Urgency")
            self.send_response(201)
            self.end_headers()

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    push._post(f"http://127.0.0.1:{server.server_port}/p", "vapid t=a.b.c, k=key")
    server.shutdown()
    assert seen["urgency"] == "high"
