"""Send one real certificate email through SES with the production code path (certgen.mailer).

    python scripts/send_test_email.py --sender you@gmail.com --to teammate@gmail.com

Both addresses must be verified in SES first (scripts/ses-verify.ps1) while the account is in
the sandbox. Uses the `codequest` AWS profile in ap-south-1. Prints SENT or FAILED.
"""
import argparse
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend" / "src"))

import boto3  # noqa: E402

from certgen import render_certificate, send_certificate_email  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sender", required=True)
    ap.add_argument("--to", required=True)
    ap.add_argument("--name", default="Ananya Rao")
    ap.add_argument("--base-url", default="https://main.example.amplifyapp.com/verify")
    ap.add_argument("--profile", default="codequest")
    ap.add_argument("--region", default="ap-south-1")
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    cert_id = "RP-7KQ2MX9A"
    url = f"{a.base_url.rstrip('/')}/{cert_id}"
    pdf = render_certificate(cert_id=cert_id, recipient_name=a.name, event_name="HackFest 2026 Participation",
                             event_date="2026-12-13", issuer_org="KIIT Coding Club",
                             description="For participating in the 12-hour hackathon",
                             verify_url=url, issued_at="2026-12-13T09:15:02Z")
    ses = boto3.Session(profile_name=a.profile, region_name=a.region).client("ses")
    status = send_certificate_email(to_email=a.to, recipient_name=a.name, event_name="HackFest 2026 Participation",
                                    cert_id=cert_id, verify_url=url, pdf_bytes=pdf, sender=a.sender,
                                    ses_client=ses)
    print(status)
    sys.exit(0 if status == "SENT" else 1)


if __name__ == "__main__":
    main()
