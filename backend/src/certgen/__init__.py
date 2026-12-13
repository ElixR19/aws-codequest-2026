"""TEMPORARY STUB of Aditya's certgen package (PLAN §7).
Aditya owns backend/src/certgen/ and will replace this file with the real one.
Same function signatures, so issue.py doesn't change when the real one lands.
The stub draws a plain A4 landscape certificate with a working QR code and sends
mail through SES, so the backend can be tested end to end before 2:15."""
import io
import logging
from email.mime.application import MIMEApplication
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

import boto3
from botocore.exceptions import BotoCoreError, ClientError

log = logging.getLogger()


def render_certificate(*, cert_id, recipient_name, event_name, event_date,
                       issuer_org, description, verify_url, issued_at):
    from reportlab.graphics import renderPDF
    from reportlab.graphics.barcode.qr import QrCodeWidget
    from reportlab.graphics.shapes import Drawing
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.units import cm
    from reportlab.pdfgen import canvas

    buf = io.BytesIO()
    w, h = landscape(A4)
    c = canvas.Canvas(buf, pagesize=(w, h), invariant=1)
    c.setTitle(f"Real Paper {cert_id}")
    c.setSubject(cert_id)
    c.setKeywords(f"realpaper,{cert_id}")
    c.setAuthor(issuer_org)

    c.rect(1 * cm, 1 * cm, w - 2 * cm, h - 2 * cm)
    c.setFont("Helvetica", 16)
    c.drawCentredString(w / 2, h - 3 * cm, issuer_org)
    c.setFont("Helvetica-Bold", 28)
    c.drawCentredString(w / 2, h - 5 * cm, "Certificate of Participation")
    c.setFont("Helvetica", 14)
    c.drawCentredString(w / 2, h - 6.5 * cm, "This certifies that")
    c.setFont("Helvetica-Bold", 32 if len(recipient_name) <= 30 else 22)
    c.drawCentredString(w / 2, h - 8.5 * cm, recipient_name)
    c.setFont("Helvetica", 14)
    c.drawCentredString(w / 2, h - 10 * cm, f"took part in {event_name} on {event_date}")
    if description:
        c.drawCentredString(w / 2, h - 11 * cm, description[:120])

    qr = QrCodeWidget(verify_url)
    x0, y0, x1, y1 = qr.getBounds()
    size = 3.5 * cm
    d = Drawing(size, size, transform=[size / (x1 - x0), 0, 0, size / (y1 - y0), 0, 0])
    d.add(qr)
    renderPDF.draw(d, c, w - 1.5 * cm - size, 1.7 * cm)

    c.setFont("Helvetica", 9)
    c.drawString(1.5 * cm, 1.4 * cm, f"Certificate ID: {cert_id} · Verify at {verify_url}")
    c.showPage()
    c.save()
    return buf.getvalue()


def send_certificate_email(*, to_email, recipient_name, event_name, cert_id,
                           verify_url, pdf_bytes, sender):
    try:
        msg = MIMEMultipart()
        msg["Subject"] = f"Your certificate: {event_name}"
        msg["From"] = sender
        msg["To"] = to_email
        msg.attach(MIMEText(f"Hi {recipient_name},\n\nYour certificate {cert_id} is attached.\n"
                            f"Anyone can verify it at {verify_url}\n", "plain"))
        part = MIMEApplication(pdf_bytes, _subtype="pdf")
        part.add_header("Content-Disposition", "attachment", filename=f"{cert_id}.pdf")
        msg.attach(part)
        boto3.client("ses").send_raw_email(Source=sender, Destinations=[to_email],
                                           RawMessage={"Data": msg.as_bytes()})
        return "SENT"
    except (ClientError, BotoCoreError) as e:
        log.warning("SES send failed for %s: %s", cert_id, e)
        return "FAILED"
