"""Generate docs/architecture.svg (no dependencies): python docs/architecture.py

The SVG is what the README embeds (GitHub renders it). docs/architecture.drawio is the same
picture with the official AWS icons, for diagrams.net (File > Export as > PNG for the video).
Colours follow the AWS Architecture Icons category palette.
"""
from pathlib import Path
from xml.sax.saxutils import escape

W, H = 1280, 850
OUT = Path(__file__).with_name("architecture.svg")

C = {  # AWS category colours
    "web": "#DD344C", "security": "#DD344C", "network": "#8C4FFF", "compute": "#ED7100",
    "db": "#C925D1", "storage": "#7AA116", "mgmt": "#E7157B", "biz": "#DD344C", "ink": "#232F3E",
}

parts = []


def add(s):
    parts.append(s)


def text(x, y, s, size=13, weight=400, fill=C["ink"], anchor="middle", italic=False):
    st = ' font-style="italic"' if italic else ""
    add(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{fill}" '
        f'text-anchor="{anchor}"{st}>{escape(s)}</text>')


def service(x, y, color, abbr, title, sub=None, w=150):
    """Service tile: coloured icon square + title + subtitle, top-left at (x, y)."""
    add(f'<rect x="{x}" y="{y}" width="{w}" height="64" rx="10" fill="#fff" stroke="#D5DBDB"/>')
    add(f'<rect x="{x + 10}" y="{y + 10}" width="44" height="44" rx="6" fill="{color}"/>')
    text(x + 32, y + 38, abbr, 13, 700, "#fff")
    text(x + 62, y + 29, title, 13, 700, anchor="start")
    if sub:
        text(x + 62, y + 47, sub, 11, 400, "#545B64", anchor="start")
    return (x, y, w, 64)


def arrow(x1, y1, x2, y2, color="#545B64", dashed=False, label=None, lx=None, ly=None):
    d = ' stroke-dasharray="6 4"' if dashed else ""
    m = "arrowv" if color != "#545B64" else "arrow"
    add(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="1.8"{d} '
        f'marker-end="url(#{m})"/>')
    if label:
        text(lx if lx is not None else (x1 + x2) / 2, ly if ly is not None else (y1 + y2) / 2 - 6,
             label, 11, 400, "#545B64")


def badge(x, y, n, color):
    add(f'<circle cx="{x}" cy="{y}" r="11" fill="{color}"/>')
    text(x, y + 4.5, n, 12, 700, "#fff")


def group(x, y, w, h, label, color, dashed=True):
    d = ' stroke-dasharray="5 4"' if dashed else ""
    add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="none" stroke="{color}" stroke-width="1.4"{d}/>')
    text(x + 12, y + 20, label, 12, 700, color, anchor="start")


# ------------------------------------------------------------------ canvas
add(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
    'font-family="Amazon Ember, Helvetica Neue, Arial, sans-serif">')
add('<defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
    'orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="#545B64"/></marker>'
    '<marker id="arrowv" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
    'orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="#DD344C"/></marker></defs>')
add(f'<rect width="{W}" height="{H}" fill="#FAFAF7"/>')
text(40, 44, "Real Paper: architecture", 22, 700, anchor="start")
text(40, 68, "Issue signed PDF certificates; anyone verifies them in the browser. Serverless, ap-south-1 (Mumbai).",
     13, 400, "#545B64", anchor="start")

# ------------------------------------------------------------------ people
add('<rect x="40" y="150" width="140" height="70" rx="10" fill="#fff" stroke="#232F3E"/>')
text(110, 180, "Issuer", 14, 700)
text(110, 200, "club / college office", 11, 400, "#545B64")
add('<rect x="40" y="520" width="140" height="70" rx="10" fill="#fff" stroke="#232F3E"/>')
text(110, 550, "Verifier", 14, 700)
text(110, 570, "recruiter, any phone", 11, 400, "#545B64")

# ------------------------------------------------------------------ AWS cloud
group(220, 96, 1020, 580, "AWS Cloud  ·  ap-south-1", C["ink"], dashed=False)

service(250, 150, C["web"], "AMP", "Amplify Hosting", "React (Vite) SPA", w=180)
service(250, 290, C["security"], "COG", "Amazon Cognito", "issuers group, no signup", w=180)
service(250, 520, C["web"], "AMP", "Amplify Hosting", "/verify page (public)", w=180)

service(480, 335, C["network"], "API", "API Gateway", "HTTP API · JWT auth", w=180)

group(710, 120, 210, 300, "Issuer Lambdas (JWT)", C["compute"])
service(725, 150, C["compute"], "λ", "IssueFn", "PDF+QR · hash · sign", w=180)
service(725, 228, C["compute"], "λ", "EventsFn", "create / list", w=180)
service(725, 306, C["compute"], "λ", "Revoke / Audit /", "Certificates Fn", w=180)

group(710, 440, 210, 200, "Public Lambdas (throttled)", C["compute"])
service(725, 470, C["compute"], "λ", "VerifyFn", "lookup · KMS Verify", w=180)
service(725, 552, C["compute"], "λ", "PublicKeyFn", "KMS GetPublicKey", w=180)

service(970, 130, C["security"], "KMS", "AWS KMS", "ECC P-256 sign/verify", w=240)
service(970, 222, C["storage"], "S3", "Amazon S3", "private PDFs, SSE-S3", w=240)
service(970, 314, C["db"], "DDB", "Amazon DynamoDB", "events · certs · audit", w=240)
service(970, 406, C["biz"], "SES", "Amazon SES", "emails the PDF", w=240)
service(970, 560, C["mgmt"], "CT", "CloudTrail + CloudWatch", "KMS calls · Lambda logs", w=240)

# ------------------------------------------------------------------ arrows: issue path
arrow(180, 185, 248, 185)
arrow(110, 220, 110, 322, dashed=True)
add('<line x1="110" y1="322" x2="248" y2="322" stroke="#545B64" stroke-width="1.8" stroke-dasharray="6 4" marker-end="url(#arrow)"/>')
text(178, 314, "sign in (SRP)", 11, 400, "#545B64")
arrow(430, 195, 520, 333, label="ID token", lx=500, ly=255)
arrow(660, 355, 723, 185)
arrow(660, 365, 723, 260)
arrow(660, 375, 723, 338)
arrow(905, 165, 968, 162)
arrow(905, 175, 968, 254)
arrow(905, 185, 968, 346)
arrow(905, 195, 968, 438)
badge(462, 300, "1", C["ink"])
badge(895, 152, "2", C["ink"])
for n, ty in (("3", 130), ("4", 222), ("5", 314), ("6", 406)):
    badge(1198, ty + 14, n, C["ink"])

# ------------------------------------------------------------------ arrows: verify path
arrow(180, 555, 248, 555)
text(214, 610, "SHA-256 in browser", 11, 700, C["security"])
text(214, 625, "file never uploaded", 11, 400, "#545B64")
V = C["security"]
arrow(430, 545, 540, 401, color=V, label="POST /verify {certId, sha256}", lx=430, ly=470)
arrow(660, 390, 723, 500, color=V)
arrow(660, 398, 723, 580, color=V)
arrow(905, 500, 968, 362, color=V, dashed=True)
arrow(905, 490, 968, 186, color=V, dashed=True)
arrow(905, 585, 968, 180, color=V, dashed=True)
badge(462, 445, "A", V)
badge(895, 472, "B", V)

# ------------------------------------------------------------------ legend
legend = [
    "1  Issuer signs in; API Gateway checks the Cognito JWT, IssueFn checks the issuers group",
    "2  IssueFn renders the PDF with its QR (reportlab) and hashes the exact bytes (SHA-256)",
    "3  KMS signs RP1|certId|eventId|sha256|issuedAt  (private key never leaves KMS)",
    "4  PDF stored privately in S3   5  record + audit row in DynamoDB   6  PDF emailed via SES",
    "A  Verifier's browser hashes the PDF and sends only the hash and ID",
    "B  VerifyFn checks the stored signature with KMS Verify and compares hashes:",
    "    GENUINE · MODIFIED · REVOKED · NOT_FOUND",
    "    The answer shows initials only, never the name or email.",
]
add('<rect x="40" y="696" width="1200" height="134" rx="8" fill="#fff" stroke="#D5DBDB"/>')
text(56, 720, "Issue (dark arrows)", 13, 700, anchor="start")
text(660, 720, "Verify (red arrows)", 13, 700, C["security"], anchor="start")
for i, line in enumerate(legend[:4]):
    add(f'<text x="56" y="{744 + 20 * i}" font-size="12" fill="#232F3E" xml:space="preserve">{escape(line)}</text>')
for i, line in enumerate(legend[4:]):
    add(f'<text x="660" y="{744 + 20 * i}" font-size="12" fill="#232F3E" xml:space="preserve">{escape(line)}</text>')

add("</svg>")
OUT.write_text("\n".join(parts), encoding="utf-8")
print(f"wrote {OUT}")
