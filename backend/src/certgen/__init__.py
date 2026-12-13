"""certgen: Real Paper's certificate PDF + QR generator and SES mailer (PLAN.md §7).

IssueFn uses exactly two functions:

    pdf = render_certificate(cert_id=..., recipient_name=..., event_name=..., event_date=...,
                             issuer_org=..., description=..., verify_url=..., issued_at=...)
    status = send_certificate_email(to_email=..., recipient_name=..., event_name=..., cert_id=...,
                                    verify_url=..., pdf_bytes=pdf, sender=...)   # 'SENT' | 'FAILED'

Hash and sign `pdf` exactly as returned: the same bytes go to S3 and into the email.
"""
from .mailer import send_certificate_email
from .pdf import render_certificate

__all__ = ["render_certificate", "send_certificate_email"]
