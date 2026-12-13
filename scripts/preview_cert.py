"""Render a sample certificate locally so it can be eyeballed.

    python scripts/preview_cert.py                      # writes demo/preview.pdf
    python scripts/preview_cert.py --name "Zoë D'Souza" --png   # also writes demo/preview.png

--png needs pypdfium2 (dev only, not in the Lambda layer).
"""
import argparse
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend" / "src"))

from certgen import render_certificate  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cert-id", default="RP-7KQ2MX9A")
    ap.add_argument("--name", default="Ananya Rao")
    ap.add_argument("--event", default="HackFest 2026 Participation")
    ap.add_argument("--date", default="2026-12-13")
    ap.add_argument("--org", default="KIIT Coding Club")
    ap.add_argument("--description", default="For participating in the 12-hour hackathon")
    ap.add_argument("--base-url", default="https://main.example.amplifyapp.com/verify")
    ap.add_argument("--issued-at", default="2026-12-13T09:15:02Z")
    ap.add_argument("--out", default=str(ROOT / "demo" / "preview.pdf"))
    ap.add_argument("--png", action="store_true", help="also render a PNG next to the PDF")
    a = ap.parse_args()

    pdf = render_certificate(cert_id=a.cert_id, recipient_name=a.name, event_name=a.event,
                             event_date=a.date, issuer_org=a.org, description=a.description,
                             verify_url=f"{a.base_url.rstrip('/')}/{a.cert_id}", issued_at=a.issued_at)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(pdf)
    print(f"wrote {out} ({len(pdf):,} bytes) sha256={hashlib.sha256(pdf).hexdigest()}")

    if a.png:
        import pypdfium2 as pdfium

        page = pdfium.PdfDocument(pdf)[0]
        png = out.with_suffix(".png")
        page.render(scale=2).to_pil().save(png)
        print(f"wrote {png}")


if __name__ == "__main__":
    main()
