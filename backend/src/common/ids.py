"""IDs and timestamps (PLAN §2). Alphabet has no 0/O/1/I/L so IDs are easy to read aloud."""
import re
import secrets
from datetime import datetime, timezone

ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
CERT_ID_RE = re.compile(r"^RP-[A-HJ-NP-Z2-9]{8}$")
EVENT_ID_RE = re.compile(r"^EV-[A-HJ-NP-Z2-9]{6}$")


def _rand(n):
    return "".join(secrets.choice(ALPHABET) for _ in range(n))


def new_cert_id():
    return "RP-" + _rand(8)


def new_event_id():
    return "EV-" + _rand(6)


def rand4():
    return _rand(4)


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
