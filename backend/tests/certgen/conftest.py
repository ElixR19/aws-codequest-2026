"""Shared fixtures for the certgen tests. Run from the repo root:

    C:\\Users\\KIIT\\venvs\\codequest\\Scripts\\python.exe -m pytest backend/tests/certgen -q

Dev-only test deps (not in the Lambda layer): pytest, pypdf, pypdfium2, zxing-cpp.
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend" / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

BASE_URL = "https://main.d1a2b3c4d5e6f7.amplifyapp.com/verify"


@pytest.fixture
def cert_kwargs():
    """Exactly the keyword arguments IssueFn passes (PLAN §5 step 2)."""
    cert_id = "RP-7KQ2MX9A"
    return dict(
        cert_id=cert_id,
        recipient_name="Ananya Rao",
        event_name="HackFest 2026 Participation",
        event_date="2026-12-13",
        issuer_org="KIIT Coding Club",
        description="For participating in the 12-hour hackathon",
        verify_url=f"{BASE_URL}/{cert_id}",
        issued_at="2026-12-13T09:15:02Z",
    )


@pytest.fixture
def root():
    return ROOT
