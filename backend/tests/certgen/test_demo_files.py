"""Tests for scripts/make_tampered.py and the sample data: the demo must show MODIFIED and NOT_FOUND."""
import csv
import hashlib
import io
import json
import re

import pytest
from pypdf import PdfReader

import make_tampered as mt
from certgen import render_certificate

BROWSER_ID_RE = re.compile(r"RP-[A-HJ-NP-Z2-9]{8}")
NAME_RE = re.compile(r"^[^\W\d_]+(?:[ .'\-]+[^\W\d_]+)*\.?$")  # letters, spaces, .'-
BASE = "https://main.d1a2b3c4d5e6f7.amplifyapp.com/verify"


@pytest.fixture
def genuine(cert_kwargs):
    return render_certificate(**cert_kwargs)


def _text(b):
    return PdfReader(io.BytesIO(b)).pages[0].extract_text()


def _browser_id(b):
    return BROWSER_ID_RE.findall(b.decode("latin1"))


# --------------------------------------------------------------------------- tampered.pdf
def test_tampered_keeps_id_and_qr_but_changes_name_and_hash(genuine, cert_kwargs):
    tampered = mt.tamper_name(genuine, "Ananya Rao", "Ankita Rao")
    assert hashlib.sha256(tampered).hexdigest() != hashlib.sha256(genuine).hexdigest()
    text = _text(tampered)
    assert "Ankita Rao" in text and "Ananya Rao" not in text
    # Same ID in the bytes, so the browser sends the real ID with a different hash -> MODIFIED.
    assert set(_browser_id(tampered)) == {"RP-7KQ2MX9A"}
    assert PdfReader(io.BytesIO(tampered)).metadata.subject == "RP-7KQ2MX9A"
    assert f"Verify at {cert_kwargs['verify_url']}" in text


def test_tampered_qr_still_points_at_the_real_record(genuine, cert_kwargs):
    from test_pdf import _decode_qr

    assert _decode_qr(mt.tamper_name(genuine, "Ananya Rao", "Ankita Rao")) == [cert_kwargs["verify_url"]]


def test_tampered_name_is_recentred(genuine):
    """A longer name must start further left, so the forgery looks clean on screen."""
    xs = {}
    for new in ("Ankita Rao", "Ananya Raghunathan"):
        found = []

        def visit(t, cm, tm, fd, fs, found=found, new=new):
            if new in t:
                found.append(tm[4])

        PdfReader(io.BytesIO(mt.tamper_name(genuine, "Ananya Rao", new))).pages[0].extract_text(visitor_text=visit)
        xs[new] = found[0]
    assert xs["Ananya Raghunathan"] < xs["Ankita Rao"]


def test_tamper_handles_special_characters(cert_kwargs):
    pdf = render_certificate(**dict(cert_kwargs, recipient_name="Zoë D'Souza"))
    out = mt.tamper_name(pdf, "Zoë D'Souza", "Zoe (Fake) D'Souza")
    assert "Zoe (Fake) D'Souza" in _text(out)


def test_tamper_rejects_a_name_that_is_not_there(genuine):
    with pytest.raises(ValueError):
        mt.tamper_name(genuine, "Somebody Else", "X Y")


# --------------------------------------------------------------------------- forged.pdf
def test_forged_has_a_valid_looking_but_unissued_id():
    forged = mt.make_forged(BASE)
    assert set(_browser_id(forged)) == {mt.FORGED_ID}
    assert re.fullmatch(r"RP-[A-HJ-NP-Z2-9]{8}", mt.FORGED_ID)
    assert f"Verify at {BASE}/{mt.FORGED_ID}" in _text(forged)


def test_forged_differs_from_any_genuine(genuine):
    assert mt.make_forged(BASE) != genuine


def test_cli_writes_all_three_files(tmp_path):
    g, t, f = tmp_path / "genuine.pdf", tmp_path / "tampered.pdf", tmp_path / "forged.pdf"
    mt.main(["sample-genuine", "--base-url", BASE, "--out", str(g)])
    mt.main(["tampered", "--genuine", str(g), "--old-name", "Ananya Rao", "--new-name", "Ankita Rao",
             "--out", str(t)])
    mt.main(["forged", "--base-url", BASE, "--out", str(f)])
    hashes = {hashlib.sha256(p.read_bytes()).hexdigest() for p in (g, t, f)}
    assert len(hashes) == 3


# --------------------------------------------------------------------------- sample data
def test_members_csv_is_valid_and_made_up(root):
    with open(root / "sample-data" / "members.csv", newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert list(rows[0].keys()) == ["name", "email"]
    assert len(rows) == 10
    names = [r["name"] for r in rows]
    assert len(set(names)) == 10
    for r in rows:
        assert 2 <= len(r["name"]) <= 60 and NAME_RE.match(r["name"]), r["name"]
        assert r["email"].endswith("@example.com"), r["email"]
    # Every name must fit on the certificate.
    for n in names:
        render_certificate(cert_id="RP-7KQ2MX9A", recipient_name=n, event_name="E", event_date="2026-12-13",
                           issuer_org="KIIT Coding Club", description="", verify_url=f"{BASE}/RP-7KQ2MX9A",
                           issued_at="2026-12-13T09:15:02Z")


def test_members_with_errors_csv_has_rows_the_api_rejects(root):
    with open(root / "sample-data" / "members-with-errors.csv", newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    bad = [r for r in rows if not (2 <= len(r["name"].strip()) <= 60 and NAME_RE.match(r["name"].strip()))
           or (r["email"] and not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", r["email"]))]
    assert 1 <= len(bad) < len(rows)


def test_events_json_matches_the_create_event_contract(root):
    events = json.loads((root / "sample-data" / "events.json").read_text(encoding="utf-8"))
    assert len(events) == 2
    for e in events:
        assert set(e) == {"name", "date", "issuerOrg", "description"}
        assert 3 <= len(e["name"]) <= 80
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", e["date"])
        assert 2 <= len(e["issuerOrg"]) <= 60
        assert len(e["description"]) <= 200


def test_tamper_is_an_incremental_save(genuine):
    """Like a real editor's save: the original bytes stay, the edit is appended. Viewers show the edit."""
    import pypdfium2 as pdfium

    tampered = mt.tamper_name(genuine, "Ananya Rao", "Ankita Rao")
    assert tampered.startswith(genuine.rstrip(b"\n"))
    page = pdfium.PdfDocument(tampered)[0]
    shown = page.get_textpage().get_text_range()
    assert "Ankita Rao" in shown and "Ananya Rao" not in shown
