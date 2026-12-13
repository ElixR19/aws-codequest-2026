"""Certificate PDF renderer (PLAN.md §7).

render_certificate(...) -> bytes draws one A4-landscape certificate with reportlab only:
  * the QR code comes from reportlab's own QrCodeWidget (no `qrcode` / extra Pillow code path),
  * the certificate ID is printed in the footer, next to the QR, and in the PDF metadata
    (/Title, /Subject, /Keywords). The metadata is never compressed, so the browser can
    find the ID by searching the raw bytes for RP-[A-HJ-NP-Z2-9]{8},
  * Canvas(invariant=1) removes the random document ID and the timestamps, so the same
    inputs always give the same bytes (and therefore the same SHA-256).

Only the 14 built-in PDF fonts are used, so the Lambda layer needs no font files.
They cover Latin-1 / Windows-1252 (so accented names like "Zoë" work); characters
outside that set are replaced with "?" rather than drawn as empty boxes.
"""
from __future__ import annotations

import io
import re
from datetime import date, datetime

from reportlab.graphics import renderPDF
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import cm
from reportlab.lib.utils import simpleSplit
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas

CERT_ID_RE = re.compile(r"^RP-[A-HJ-NP-Z2-9]{8}$")

PAGE_W, PAGE_H = landscape(A4)  # 841.9 x 595.3 pt

# Palette: deep navy ink, warm gold accents, soft greys for supporting text.
NAVY = HexColor("#14213D")
GOLD = HexColor("#B8892B")
GOLD_LIGHT = HexColor("#E9D8A6")
INK = HexColor("#2B2D42")
MUTED = HexColor("#6B7280")
PAPER = HexColor("#FFFDF7")

SERIF = "Times-Roman"
SERIF_BOLD = "Times-Bold"
SERIF_ITALIC = "Times-Italic"
SANS = "Helvetica"
SANS_BOLD = "Helvetica-Bold"
MONO_BOLD = "Courier-Bold"

QR_SIZE = 3.5 * cm
CONTENT_W = PAGE_W - 6 * cm  # width available for centred text lines


# ----------------------------------------------------------------------------- helpers
def _latin1(text: str) -> str:
    """Keep only what the built-in fonts can draw (cp1252); swap the rest for '?'.
    Also flattens newlines/tabs so a stray CR in a CSV cell can't break the layout."""
    text = re.sub(r"\s+", " ", str(text or "")).strip()
    return text.encode("cp1252", errors="replace").decode("cp1252")


def _fit_size(text: str, font: str, max_size: float, min_size: float, max_width: float) -> float:
    """Largest font size (stepping 0.5 pt) at which `text` fits in `max_width`."""
    size = max_size
    while size > min_size and stringWidth(text, font, size) > max_width:
        size -= 0.5
    return size


def _human_date(value: str) -> str:
    """'2026-12-13' -> '13 December 2026'. Anything unparseable is printed as given."""
    try:
        d = date.fromisoformat(value.strip())
    except (ValueError, AttributeError):
        return _latin1(value)
    return f"{d.day} {d.strftime('%B %Y')}"


def _short_date(iso_ts: str) -> str:
    """'2026-12-13T09:15:02Z' -> '13 Dec 2026'."""
    try:
        d = datetime.fromisoformat(iso_ts.strip().replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        return _latin1(iso_ts)
    return f"{d.day} {d.strftime('%b %Y')}"


def _spaced(c: canvas.Canvas, text: str, font: str, size: float, y: float, spacing: float, color) -> None:
    """Centred, letter-spaced text (used for small-caps style headings)."""
    width = stringWidth(text, font, size) + spacing * (len(text) - 1)
    c.saveState()  # Tc (char spacing) is graphics state: keep it from leaking into later text
    t = c.beginText((PAGE_W - width) / 2, y)
    t.setFont(font, size)
    t.setCharSpace(spacing)
    t.setFillColor(color)
    t.textOut(text)
    c.drawText(t)
    c.restoreState()


# ----------------------------------------------------------------------------- drawing
def _frame(c: canvas.Canvas) -> None:
    c.setFillColor(PAPER)
    c.rect(0, 0, PAGE_W, PAGE_H, stroke=0, fill=1)
    # Outer navy frame, inner thin gold frame.
    c.setStrokeColor(NAVY)
    c.setLineWidth(3)
    c.rect(0.9 * cm, 0.9 * cm, PAGE_W - 1.8 * cm, PAGE_H - 1.8 * cm)
    c.setStrokeColor(GOLD)
    c.setLineWidth(0.8)
    c.rect(1.25 * cm, 1.25 * cm, PAGE_W - 2.5 * cm, PAGE_H - 2.5 * cm)
    # Small gold diamonds in the four corners of the inner frame.
    c.setFillColor(GOLD)
    for x, y in ((1.25 * cm, 1.25 * cm), (PAGE_W - 1.25 * cm, 1.25 * cm),
                 (1.25 * cm, PAGE_H - 1.25 * cm), (PAGE_W - 1.25 * cm, PAGE_H - 1.25 * cm)):
        p = c.beginPath()
        p.moveTo(x, y + 6)
        p.lineTo(x + 6, y)
        p.lineTo(x, y - 6)
        p.lineTo(x - 6, y)
        p.close()
        c.drawPath(p, stroke=0, fill=1)


def _rule(c: canvas.Canvas, y: float, half_width: float) -> None:
    """Gold rule with a dot in the middle."""
    c.setStrokeColor(GOLD)
    c.setLineWidth(0.9)
    c.line(PAGE_W / 2 - half_width, y, PAGE_W / 2 - 6, y)
    c.line(PAGE_W / 2 + 6, y, PAGE_W / 2 + half_width, y)
    c.setFillColor(GOLD)
    c.circle(PAGE_W / 2, y, 2, stroke=0, fill=1)


def _seal(c: canvas.Canvas, cx: float, cy: float) -> None:
    """Round 'digitally signed' seal between the signature line and the QR."""
    c.setStrokeColor(GOLD)
    c.setFillColor(GOLD_LIGHT)
    c.setLineWidth(1.2)
    c.circle(cx, cy, 34, stroke=1, fill=1)
    c.setLineWidth(0.6)
    c.circle(cx, cy, 29, stroke=1, fill=0)
    # Tick mark.
    c.setStrokeColor(NAVY)
    c.setLineWidth(2.6)
    c.setLineCap(1)
    c.setLineJoin(1)
    p = c.beginPath()
    p.moveTo(cx - 10, cy + 6)
    p.lineTo(cx - 3, cy - 1)
    p.lineTo(cx + 11, cy + 13)
    c.drawPath(p, stroke=1, fill=0)
    c.setFillColor(NAVY)
    c.setFont(SANS_BOLD, 6.2)
    c.drawCentredString(cx, cy - 11, "DIGITALLY")
    c.drawCentredString(cx, cy - 18, "SIGNED")


def _qr(c: canvas.Canvas, url: str, x: float, y: float, size: float) -> None:
    """Draw a QR code for `url` as vector shapes, `size` points square, bottom-left at (x, y)."""
    widget = QrCodeWidget(url, barLevel="M")  # M = 15% error correction: survives a phone photo
    x0, y0, x1, y1 = widget.getBounds()
    w, h = x1 - x0, y1 - y0
    d = Drawing(size, size, transform=[size / w, 0, 0, size / h, -x0 * size / w, -y0 * size / h])
    d.add(widget)
    renderPDF.draw(d, c, x, y)


# ----------------------------------------------------------------------------- public API
def render_certificate(*, cert_id: str, recipient_name: str, event_name: str, event_date: str,
                       issuer_org: str, description: str, verify_url: str, issued_at: str) -> bytes:
    """Return the final PDF bytes. A4 landscape. QR (reportlab QrCodeWidget) encodes verify_url.
    Footer: 'Certificate ID: RP-XXXXXXXX · Verify at <verify_url>'.
    Metadata: title='Real Paper {cert_id}', subject=cert_id, keywords='realpaper,{cert_id}'.
    Deterministic: the same arguments always produce the same bytes.

    Raises ValueError if cert_id doesn't match the PLAN §2 format, or if the name or URL is empty.
    """
    if not isinstance(cert_id, str) or not CERT_ID_RE.match(cert_id):
        raise ValueError(f"cert_id must match {CERT_ID_RE.pattern}")
    if not (recipient_name or "").strip():
        raise ValueError("recipient_name is required")
    if not (verify_url or "").strip():
        raise ValueError("verify_url is required")

    name = _latin1(recipient_name)
    event = _latin1(event_name)
    org = _latin1(issuer_org)
    desc = _latin1(description)
    url = verify_url.strip()

    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=(PAGE_W, PAGE_H), invariant=1, pageCompression=1)
    c.setTitle(f"Real Paper {cert_id}")
    c.setSubject(cert_id)
    c.setKeywords(f"realpaper,{cert_id}")
    c.setAuthor(org or "Real Paper")
    c.setCreator("Real Paper certgen")

    _frame(c)

    # --- Header: issuer, title -------------------------------------------------------------
    header = org.upper() if org else "REAL PAPER"
    hsize = _fit_size(header, SANS_BOLD, 13, 7, CONTENT_W - 2.2 * len(header))
    _spaced(c, header, SANS_BOLD, hsize, PAGE_H - 2.75 * cm, 2.2, NAVY)
    _rule(c, PAGE_H - 3.25 * cm, 120)

    _spaced(c, "CERTIFICATE", SERIF_BOLD, 40, PAGE_H - 4.95 * cm, 6, NAVY)
    c.setFillColor(GOLD)
    c.setFont(SERIF_ITALIC, 20)
    c.drawCentredString(PAGE_W / 2, PAGE_H - 5.95 * cm, "of Participation")

    # --- Recipient ---------------------------------------------------------------------------
    c.setFillColor(MUTED)
    c.setFont(SANS, 11.5)
    c.drawCentredString(PAGE_W / 2, PAGE_H - 7.3 * cm, "This is to certify that")

    nsize = _fit_size(name, SERIF_BOLD, 38, 16, CONTENT_W - 2 * cm)
    name_y = PAGE_H - 9.05 * cm
    c.setFillColor(NAVY)
    c.setFont(SERIF_BOLD, nsize)
    c.drawCentredString(PAGE_W / 2, name_y, name)
    half = max(stringWidth(name, SERIF_BOLD, nsize) / 2 + 24, 150)
    c.setStrokeColor(GOLD)
    c.setLineWidth(0.8)
    c.line(PAGE_W / 2 - half, name_y - 10, PAGE_W / 2 + half, name_y - 10)

    # --- Event ---------------------------------------------------------------------------------
    c.setFillColor(MUTED)
    c.setFont(SANS, 11.5)
    c.drawCentredString(PAGE_W / 2, PAGE_H - 10.4 * cm, "has successfully participated in")

    esize = _fit_size(event, SERIF_BOLD, 22, 12, CONTENT_W)
    c.setFillColor(INK)
    c.setFont(SERIF_BOLD, esize)
    c.drawCentredString(PAGE_W / 2, PAGE_H - 11.35 * cm, event)

    c.setFillColor(MUTED)
    c.setFont(SANS, 11.5)
    c.drawCentredString(PAGE_W / 2, PAGE_H - 12.2 * cm, f"held on {_human_date(event_date)}")

    # Description: up to 2 lines; shrink, then truncate with an ellipsis as a last resort.
    if desc:
        dsize, max_w = 11.5, CONTENT_W - 3 * cm
        lines = simpleSplit(desc, SERIF_ITALIC, dsize, max_w)
        while len(lines) > 2 and dsize > 9:
            dsize -= 0.5
            lines = simpleSplit(desc, SERIF_ITALIC, dsize, max_w)
        if len(lines) > 2:
            lines = lines[:2]
            while stringWidth(lines[1] + "...", SERIF_ITALIC, dsize) > max_w:
                lines[1] = lines[1][:-1]
            lines[1] = lines[1].rstrip() + "..."
        c.setFillColor(INK)
        c.setFont(SERIF_ITALIC, dsize)
        y = PAGE_H - 13.15 * cm
        for line in lines:
            c.drawCentredString(PAGE_W / 2, y, line)
            y -= dsize + 3

    # --- Bottom band: issuer signature line | seal | QR ---------------------------------------
    base_y = 2.55 * cm  # baseline of the small captions
    left_cx = 2.4 * cm + 4.2 * cm
    c.setStrokeColor(INK)
    c.setLineWidth(0.7)
    c.line(left_cx - 4 * cm, base_y + 1.05 * cm, left_cx + 4 * cm, base_y + 1.05 * cm)
    osize = _fit_size(org or "Real Paper", SERIF_BOLD, 12.5, 8, 8 * cm)
    c.setFillColor(NAVY)
    c.setFont(SERIF_BOLD, osize)
    c.drawCentredString(left_cx, base_y + 0.45 * cm, org or "Real Paper")
    c.setFillColor(MUTED)
    c.setFont(SANS, 8.5)
    c.drawCentredString(left_cx, base_y, f"Issuer  ·  Issued {_short_date(issued_at)}")

    _seal(c, PAGE_W / 2, base_y + 1.0 * cm)

    qr_x = PAGE_W - 2.2 * cm - QR_SIZE
    qr_y = base_y - 0.05 * cm
    _qr(c, url, qr_x, qr_y, QR_SIZE)
    c.setFillColor(NAVY)
    c.setFont(MONO_BOLD, 10.5)
    c.drawRightString(qr_x - 0.35 * cm, qr_y + QR_SIZE / 2 + 2, cert_id)
    c.setFillColor(MUTED)
    c.setFont(SANS, 8)
    c.drawRightString(qr_x - 0.35 * cm, qr_y + QR_SIZE / 2 - 10, "Scan to verify")

    # --- Footer --------------------------------------------------------------------------------
    footer = f"Certificate ID: {cert_id} · Verify at {url}"
    fsize = _fit_size(footer, SANS, 8.5, 5.5, PAGE_W - 3.4 * cm)
    c.setFillColor(MUTED)
    c.setFont(SANS, fsize)
    c.drawCentredString(PAGE_W / 2, 1.55 * cm, footer)

    c.showPage()
    c.save()
    return buf.getvalue()
