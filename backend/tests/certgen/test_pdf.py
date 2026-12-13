"""Tests for certgen.render_certificate (PLAN §7)."""
import hashlib
import inspect
import io
import re

import pypdfium2 as pdfium
import pytest
import zxingcpp
from pypdf import PdfReader

from certgen import render_certificate
from certgen import pdf as pdfmod

# The exact regex the browser uses to find the ID in a dropped file (PLAN §7).
BROWSER_ID_RE = re.compile(r"RP-[A-HJ-NP-Z2-9]{8}")


def _text(pdf_bytes):
    return PdfReader(io.BytesIO(pdf_bytes)).pages[0].extract_text()


def _decode_qr(pdf_bytes, scale=3):
    """Rasterise page 1 (like a phone camera would see it) and decode every QR on it."""
    img = pdfium.PdfDocument(pdf_bytes)[0].render(scale=scale).to_pil()
    return [r.text for r in zxingcpp.read_barcodes(img) if r.format == zxingcpp.BarcodeFormat.QRCode]


# --------------------------------------------------------------------------- contract
def test_signature_matches_plan_section_7():
    params = inspect.signature(render_certificate).parameters
    assert list(params) == ["cert_id", "recipient_name", "event_name", "event_date",
                            "issuer_org", "description", "verify_url", "issued_at"]
    assert all(p.kind is inspect.Parameter.KEYWORD_ONLY for p in params.values())


def test_returns_a_single_page_a4_landscape_pdf(cert_kwargs):
    pdf = render_certificate(**cert_kwargs)
    assert isinstance(pdf, bytes)
    assert pdf.startswith(b"%PDF-") and pdf.rstrip().endswith(b"%%EOF")
    reader = PdfReader(io.BytesIO(pdf))
    assert len(reader.pages) == 1
    box = reader.pages[0].mediabox
    assert (round(float(box.width)), round(float(box.height))) == (842, 595)


def test_small_enough_for_s3_and_email(cert_kwargs):
    assert len(render_certificate(**cert_kwargs)) < 50_000


# --------------------------------------------------------------------------- determinism
def test_same_inputs_give_identical_bytes(cert_kwargs):
    a = render_certificate(**cert_kwargs)
    b = render_certificate(**cert_kwargs)
    assert a == b
    assert hashlib.sha256(a).hexdigest() == hashlib.sha256(b).hexdigest()


def test_no_random_document_id_or_timestamp(cert_kwargs):
    pdf = render_certificate(**cert_kwargs)
    info = PdfReader(io.BytesIO(pdf)).metadata
    assert "2000" in str(info.get("/CreationDate", ""))  # invariant mode pins the date


@pytest.mark.parametrize("field,value", [
    ("recipient_name", "Ankita Rao"),
    ("event_name", "HackFest 2027 Participation"),
    ("event_date", "2026-12-14"),
    ("issuer_org", "KIIT Robotics Society"),
    ("description", "For winning the hackathon"),
    ("issued_at", "2026-12-14T09:15:02Z"),  # only the date is printed
    ("cert_id", "RP-7KQ2MX9B"),
])
def test_any_changed_field_changes_the_hash(cert_kwargs, field, value):
    original = hashlib.sha256(render_certificate(**cert_kwargs)).hexdigest()
    changed = dict(cert_kwargs, **{field: value})
    if field == "cert_id":
        changed["verify_url"] = cert_kwargs["verify_url"].replace("RP-7KQ2MX9A", value)
    assert hashlib.sha256(render_certificate(**changed)).hexdigest() != original


# --------------------------------------------------------------------------- cert ID + metadata
def test_metadata_carries_the_cert_id(cert_kwargs):
    info = PdfReader(io.BytesIO(render_certificate(**cert_kwargs))).metadata
    assert info.title == "Real Paper RP-7KQ2MX9A"
    assert info.subject == "RP-7KQ2MX9A"
    assert info["/Keywords"] == "realpaper,RP-7KQ2MX9A"
    assert info.author == "KIIT Coding Club"


def test_browser_finds_the_cert_id_in_raw_bytes(cert_kwargs):
    """The frontend decodes the file as latin1 and regex-searches it (PLAN §7)."""
    raw = render_certificate(**cert_kwargs).decode("latin1")
    found = set(BROWSER_ID_RE.findall(raw))
    assert found == {"RP-7KQ2MX9A"}


def test_footer_and_visible_text(cert_kwargs):
    text = _text(render_certificate(**cert_kwargs))
    assert f"Certificate ID: RP-7KQ2MX9A · Verify at {cert_kwargs['verify_url']}" in text
    for expected in ["Ananya Rao", "HackFest 2026 Participation", "13 December 2026",
                     "For participating in the 12-hour hackathon", "Issued 13 Dec 2026",
                     "CERTIFICATE", "Scan to verify"]:
        assert expected in text


# --------------------------------------------------------------------------- QR
def test_qr_scans_to_the_verify_url(cert_kwargs):
    assert _decode_qr(render_certificate(**cert_kwargs)) == [cert_kwargs["verify_url"]]


def test_qr_still_scans_at_low_resolution(cert_kwargs):
    """~100 dpi: roughly a quick phone photo of a printed page."""
    assert _decode_qr(render_certificate(**cert_kwargs), scale=1.4) == [cert_kwargs["verify_url"]]


def test_qr_scans_with_a_long_amplify_url(cert_kwargs):
    url = "https://feature-final-demo.d3k9x7q2w8e5r1.amplifyapp.com/verify/RP-7KQ2MX9A"
    pdf = render_certificate(**dict(cert_kwargs, verify_url=url))
    assert _decode_qr(pdf) == [url]


# --------------------------------------------------------------------------- layout edge cases
LONG = dict(
    recipient_name="Venkata Subrahmanya Lakshmi Narasimha Chakravarthy Iyer Jr",  # 58 chars
    event_name="National Level Inter-College Hackathon on Cloud Computing and Security 2026",
    issuer_org="School of Computer Engineering, Kalinga Institute of Industrial Technology",
    description="x " * 99 + "end",  # 200 chars, the API max
)


def test_long_values_shrink_to_fit_inside_the_frame(cert_kwargs):
    pdf = render_certificate(**dict(cert_kwargs, **LONG))
    text = _text(pdf)
    assert LONG["recipient_name"] in text
    assert LONG["event_name"] in text
    # Every visible character must be inside the inner frame (1.25 cm margin).
    margin = pdfmod.cm * 1.25
    xs = []

    def visitor(t, cm, tm, font_dict, font_size):
        if t.strip():
            xs.append(tm[4])

    PdfReader(io.BytesIO(pdf)).pages[0].extract_text(visitor_text=visitor)
    assert xs and min(xs) > margin
    assert _decode_qr(pdf) == [cert_kwargs["verify_url"]]


@pytest.mark.parametrize("value", ["Ananya Rao", LONG["recipient_name"], "Li", "A" * 60])
def test_name_never_wider_than_content_area(value):
    size = pdfmod._fit_size(value, pdfmod.SERIF_BOLD, 38, 16, pdfmod.CONTENT_W - 2 * pdfmod.cm)
    width = pdfmod.stringWidth(value, pdfmod.SERIF_BOLD, size)
    assert 16 <= size <= 38
    assert width <= pdfmod.CONTENT_W - 2 * pdfmod.cm or size == 16
    assert width <= pdfmod.PAGE_W - 2.5 * pdfmod.cm  # always inside the inner frame


def test_overlong_description_is_cut_to_two_lines_with_ellipsis(cert_kwargs):
    words = " ".join(["participating"] * 40)  # far more than two lines
    text = _text(render_certificate(**dict(cert_kwargs, description=words)))
    assert "..." in text
    assert text.count("participating") < 40


def test_empty_description_is_fine(cert_kwargs):
    pdf = render_certificate(**dict(cert_kwargs, description=""))
    assert "Ananya Rao" in _text(pdf)


def test_accented_names_render(cert_kwargs):
    text = _text(render_certificate(**dict(cert_kwargs, recipient_name="Zoë D'Souza-Pérez")))
    assert "Zoë D'Souza-Pérez" in text


def test_non_latin_names_do_not_crash(cert_kwargs):
    pdf = render_certificate(**dict(cert_kwargs, recipient_name="अनन्या Rao"))
    assert "Rao" in _text(pdf)


def test_newlines_in_csv_cells_are_flattened(cert_kwargs):
    text = _text(render_certificate(**dict(cert_kwargs, recipient_name="Ananya\r\nRao")))
    assert "Ananya Rao" in text


def test_unparseable_dates_are_printed_as_given(cert_kwargs):
    text = _text(render_certificate(**dict(cert_kwargs, event_date="Dec 2026", issued_at="soon")))
    assert "held on Dec 2026" in text and "Issued soon" in text


@pytest.mark.parametrize("value,expected", [
    ("2026-12-13", "13 December 2026"), ("2027-01-05", "5 January 2027"), ("13/12/2026", "13/12/2026")])
def test_human_date(value, expected):
    assert pdfmod._human_date(value) == expected


# --------------------------------------------------------------------------- validation
@pytest.mark.parametrize("bad", ["", "RP-7KQ2MX9", "RP-7KQ2MX9AA", "RP-0KQ2MX9A", "RP-OKQ2MX9A",
                                 "RP-1KQ2MX9A", "RP-IKQ2MX9A", "rp-7kq2mx9a", None])
def test_rejects_bad_cert_ids(cert_kwargs, bad):
    with pytest.raises(ValueError):
        render_certificate(**dict(cert_kwargs, cert_id=bad))


@pytest.mark.parametrize("field", ["recipient_name", "verify_url"])
def test_rejects_empty_required_fields(cert_kwargs, field):
    with pytest.raises(ValueError):
        render_certificate(**dict(cert_kwargs, **{field: "  "}))


def test_rejects_positional_arguments(cert_kwargs):
    with pytest.raises(TypeError):
        render_certificate(*cert_kwargs.values())
