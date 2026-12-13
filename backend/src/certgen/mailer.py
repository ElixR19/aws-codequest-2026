"""Certificate email through Amazon SES (PLAN.md §7).

send_certificate_email(...) builds a MIME message (plain text + HTML + the PDF attached as
{cert_id}.pdf) and sends it with SES SendRawEmail. It never raises: any failure, including
"address not verified" in the SES sandbox, is logged and returned as 'FAILED', so IssueFn
can still issue the certificate.

Privacy: logs carry the certificate ID and the SES error code only, never the address or name.
"""
from __future__ import annotations

import html
import logging
import re
import time
from email.message import EmailMessage
from email.utils import formataddr

log = logging.getLogger(__name__)

SENT = "SENT"
FAILED = "FAILED"

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_ses_client = None

# The SES sandbox allows 1 message/second. IssueFn sends up to 10 in a row, so a throttled
# send is retried twice with a short pause instead of being marked FAILED straight away.
_THROTTLE_CODES = {"Throttling", "ThrottlingException", "TooManyRequestsException"}
_RETRIES = 2
_sleep = time.sleep  # patched in tests


def _client():
    """One SES client per Lambda container (region comes from AWS_REGION in Lambda)."""
    global _ses_client
    if _ses_client is None:
        import boto3  # imported lazily so render-only callers never need boto3

        _ses_client = boto3.client("ses")
    return _ses_client


def _one_line(value: str) -> str:
    """Header-safe text: no CR/LF (blocks header injection), trimmed."""
    return re.sub(r"[\r\n\t]+", " ", str(value or "")).strip()


def build_message(*, to_email: str, recipient_name: str, event_name: str, cert_id: str,
                  verify_url: str, pdf_bytes: bytes, sender: str) -> EmailMessage:
    """Build the MIME message (separate from sending so it can be unit-tested)."""
    name = _one_line(recipient_name)
    event = _one_line(event_name)
    first = name.split(" ")[0] if name else "there"

    msg = EmailMessage()
    msg["Subject"] = f"Your certificate: {event}"
    msg["From"] = formataddr(("Real Paper", _one_line(sender)))
    msg["To"] = _one_line(to_email)

    msg.set_content(
        f"Hi {first},\n\n"
        f"Your certificate for {event} is attached ({cert_id}.pdf).\n\n"
        f"Certificate ID: {cert_id}\n"
        f"Anyone can check that it is genuine here: {verify_url}\n"
        "They can scan the QR code on the certificate or drop the PDF on that page. "
        "The file is checked in their browser and is never uploaded.\n\n"
        "Please share the PDF exactly as you received it: any edit, even re-saving it, "
        "makes it show as Modified.\n\n"
        "Real Paper\n"
    )

    e = html.escape
    msg.add_alternative(f"""\
<!doctype html>
<html><body style="margin:0;padding:24px;background:#f5f3ee;font-family:Arial,Helvetica,sans-serif;color:#2b2d42">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:560px;margin:0 auto;background:#ffffff;border-radius:10px;border-top:4px solid #b8892b">
    <tr><td style="padding:28px 32px">
      <p style="margin:0 0 4px;font-size:12px;letter-spacing:2px;color:#b8892b;font-weight:bold">REAL PAPER</p>
      <h1 style="margin:0 0 18px;font-size:22px;color:#14213d">Your certificate is ready</h1>
      <p style="margin:0 0 14px;font-size:15px;line-height:1.5">Hi {e(first)},</p>
      <p style="margin:0 0 14px;font-size:15px;line-height:1.5">Your certificate for <strong>{e(event)}</strong> is attached as <strong>{e(cert_id)}.pdf</strong>.</p>
      <p style="margin:0 0 6px;font-size:13px;color:#6b7280">Certificate ID</p>
      <p style="margin:0 0 20px;font-family:Consolas,Menlo,monospace;font-size:18px;font-weight:bold;color:#14213d">{e(cert_id)}</p>
      <p style="margin:0 0 22px"><a href="{e(verify_url, quote=True)}" style="display:inline-block;background:#14213d;color:#ffffff;text-decoration:none;padding:11px 20px;border-radius:6px;font-size:14px;font-weight:bold">Verify this certificate</a></p>
      <p style="margin:0 0 10px;font-size:13px;line-height:1.5;color:#6b7280">Anyone can check it by scanning the QR code or dropping the PDF on the verify page. The file is checked in their browser and never uploaded.</p>
      <p style="margin:0;font-size:13px;line-height:1.5;color:#6b7280">Share the PDF exactly as you received it. Any edit, even re-saving it, makes it show as <em>Modified</em>.</p>
    </td></tr>
  </table>
</body></html>
""", subtype="html")

    msg.add_attachment(pdf_bytes, maintype="application", subtype="pdf", filename=f"{cert_id}.pdf")
    return msg


def send_certificate_email(*, to_email: str, recipient_name: str, event_name: str, cert_id: str,
                           verify_url: str, pdf_bytes: bytes, sender: str, ses_client=None) -> str:
    """SES SendRawEmail with the PDF attached as {cert_id}.pdf. Returns 'SENT' or 'FAILED'.
    Never raises. `ses_client` is optional (tests and local scripts pass their own)."""
    try:
        to_email = _one_line(to_email)
        sender = _one_line(sender)
        if not _EMAIL_RE.match(to_email) or not _EMAIL_RE.match(sender):
            log.warning("email skipped for %s: invalid recipient or sender address", cert_id)
            return FAILED
        if not pdf_bytes:
            log.warning("email skipped for %s: empty PDF", cert_id)
            return FAILED

        msg = build_message(to_email=to_email, recipient_name=recipient_name, event_name=event_name,
                            cert_id=cert_id, verify_url=verify_url, pdf_bytes=pdf_bytes, sender=sender)
        client = ses_client or _client()
        raw = msg.as_bytes()
        for attempt in range(_RETRIES + 1):
            try:
                resp = client.send_raw_email(Source=sender, Destinations=[to_email],
                                             RawMessage={"Data": raw})
                break
            except Exception as exc:  # noqa: BLE001
                err = getattr(exc, "response", {}).get("Error", {})
                throttled = err.get("Code") in _THROTTLE_CODES or "sending rate" in err.get("Message", "")
                if not throttled or attempt == _RETRIES:
                    raise
                _sleep(1.1 * (attempt + 1))
        log.info("email sent for %s (MessageId %s)", cert_id, resp.get("MessageId"))
        return SENT
    except Exception as exc:  # noqa: BLE001 - contract: never raise
        code = getattr(exc, "response", {}).get("Error", {}).get("Code", type(exc).__name__)
        log.warning("email FAILED for %s: %s", cert_id, code)
        return FAILED
