"""Make the demo's attack files from a genuine Real Paper certificate.

    # 1. Download a genuine certificate from the live app (Download button) to demo/genuine.pdf
    # 2. Make the tampered copy: same cert ID and QR, holder's name swapped
    python scripts/make_tampered.py tampered --genuine demo/genuine.pdf --old-name "Ananya Rao" --new-name "Ankita Rao"
    # 3. Make the forged copy: looks right, but its ID was never issued
    python scripts/make_tampered.py forged --base-url https://main.dxxxx.amplifyapp.com/verify
    # (local practice only) render a stand-in genuine.pdf without the backend
    python scripts/make_tampered.py sample-genuine --base-url https://main.dxxxx.amplifyapp.com/verify

What each one proves on /verify:
  tampered.pdf -> MODIFIED (FILE_HASH_MISMATCH): the ID is real, but the bytes no longer match the signed hash.
  forged.pdf   -> NOT_FOUND: a convincing certificate whose ID and hash were never signed by us.

The tamper is done the way a forger with a PDF editor would do it: the name in the page's
content stream is replaced (and re-centred), everything else (ID, QR, metadata) is kept.
Needs pypdf (dev only).
"""
from __future__ import annotations

import argparse
import hashlib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend" / "src"))

FORGED_ID = "RP-ZXQW7HNM"  # valid format, never issued (made up for the demo)

SAMPLE_EVENT = dict(event_name="HackFest 2026 Participation", event_date="2026-12-13",
                    issuer_org="KIIT Coding Club",
                    description="For participating in the 12-hour hackathon")


def _pdf_string(text: str) -> bytes:
    """Encode text as a PDF literal string body the way reportlab does: cp1252 bytes,
    ( ) \\ backslash-escaped, bytes >= 128 as 3-digit octal escapes."""
    out = bytearray()
    for byte in text.encode("cp1252"):
        if byte in b"()\\":
            out += b"\\" + bytes([byte])
        elif byte >= 128:
            out += b"\\%03o" % byte
        else:
            out.append(byte)
    return bytes(out)


def tamper_name(pdf_bytes: bytes, old_name: str, new_name: str) -> bytes:
    """Swap the holder's name in a certificate PDF and keep it centred. Returns new PDF bytes."""
    import io

    from pypdf import PdfReader, PdfWriter
    from pypdf.generic import NameObject
    from reportlab.pdfbase.pdfmetrics import stringWidth

    reader = PdfReader(io.BytesIO(pdf_bytes))
    # incremental=True appends the edit to the original file (like Acrobat's "save"), so the
    # untouched metadata, with the cert ID in plain text, stays exactly as issued.
    writer = PdfWriter(io.BytesIO(pdf_bytes), incremental=True)
    page = writer.pages[0]
    content = page.get_contents()
    data = content.get_data()

    # reportlab writes:  BT /F3 38 Tf ... ET  BT 1 0 0 1 <x> <y> Tm (<name>) Tj T* ET
    pattern = re.compile(rb"/(F\d+) ([\d.]+) Tf[^\n]*\n(BT 1 0 0 1 )([\d.]+)( [\d.]+ Tm \()"
                         + re.escape(_pdf_string(old_name)) + rb"(\) Tj)")
    m = pattern.search(data)
    if not m:
        raise ValueError(f"could not find the name {old_name!r} on the certificate")

    font_key, size = m.group(1).decode(), float(m.group(2))
    fonts = page["/Resources"]["/Font"]
    base_font = str(fonts[f"/{font_key}"]["/BaseFont"]).lstrip("/")
    old_x = float(m.group(4))
    new_x = old_x + (stringWidth(old_name, base_font, size) - stringWidth(new_name, base_font, size)) / 2

    replacement = (data[m.start():m.start(3)] + m.group(3) + f"{new_x:.4f}".encode() + m.group(5)
                   + _pdf_string(new_name) + m.group(6))
    data = data[:m.start()] + replacement + data[m.end():]

    content.set_data(data)
    page[NameObject("/Contents")] = writer._add_object(content)
    page.compress_content_streams()  # keep it looking like an ordinary editor's output
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def make_forged(base_url: str, cert_id: str = FORGED_ID, recipient_name: str = "Kabir Malhotra",
                issued_at: str = "2026-12-13T09:20:00Z", **event) -> bytes:
    """A convincing certificate rendered with our own generator, for an ID we never issued."""
    from certgen import render_certificate

    fields = dict(SAMPLE_EVENT, **event)
    return render_certificate(cert_id=cert_id, recipient_name=recipient_name,
                              verify_url=f"{base_url.rstrip('/')}/{cert_id}", issued_at=issued_at, **fields)


def make_sample_genuine(base_url: str, cert_id: str = "RP-7KQ2MX9A", recipient_name: str = "Ananya Rao") -> bytes:
    """Local stand-in for genuine.pdf (not signed, not in DynamoDB: for practice only)."""
    from certgen import render_certificate

    return render_certificate(cert_id=cert_id, recipient_name=recipient_name,
                              verify_url=f"{base_url.rstrip('/')}/{cert_id}",
                              issued_at="2026-12-13T09:15:02Z", **SAMPLE_EVENT)


def _write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    print(f"wrote {path} ({len(data):,} bytes) sha256={hashlib.sha256(data).hexdigest()}")


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    t = sub.add_parser("tampered", help="swap the name in a genuine certificate")
    t.add_argument("--genuine", default=str(ROOT / "demo" / "genuine.pdf"))
    t.add_argument("--old-name", required=True, help="name exactly as printed on genuine.pdf")
    t.add_argument("--new-name", required=True)
    t.add_argument("--out", default=str(ROOT / "demo" / "tampered.pdf"))

    f = sub.add_parser("forged", help="a certificate for an ID that was never issued")
    f.add_argument("--base-url", required=True, help="VERIFY_BASE_URL, e.g. https://main.dxxxx.amplifyapp.com/verify")
    f.add_argument("--cert-id", default=FORGED_ID)
    f.add_argument("--name", default="Kabir Malhotra")
    f.add_argument("--out", default=str(ROOT / "demo" / "forged.pdf"))

    g = sub.add_parser("sample-genuine", help="local practice copy of genuine.pdf (not signed)")
    g.add_argument("--base-url", required=True)
    g.add_argument("--out", default=str(ROOT / "demo" / "sample-genuine.pdf"))

    a = ap.parse_args(argv)
    if a.cmd == "tampered":
        genuine = Path(a.genuine).read_bytes()
        _write(Path(a.out), tamper_name(genuine, a.old_name, a.new_name))
    elif a.cmd == "forged":
        _write(Path(a.out), make_forged(a.base_url, cert_id=a.cert_id, recipient_name=a.name))
    else:
        _write(Path(a.out), make_sample_genuine(a.base_url))


if __name__ == "__main__":
    main()
