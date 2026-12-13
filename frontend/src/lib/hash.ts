// Everything here runs in the browser. The PDF is never uploaded.

export const CERT_ID_RE = /^RP-[A-HJ-NP-Z2-9]{8}$/

export async function sha256Hex(buf: ArrayBuffer): Promise<string> {
  const digest = await crypto.subtle.digest('SHA-256', buf)
  return Array.from(new Uint8Array(digest), (b) => b.toString(16).padStart(2, '0')).join('')
}

const ID_BODY = '[A-HJ-NP-Z2-9]{8}'
const SUBJECT_RE = new RegExp(`/Subject\\s*\\((RP-${ID_BODY})\\)`)
const ANY_RE = new RegExp(`RP-${ID_BODY}`)
const SUBJECT_HEX_RE = /\/Subject\s*<([0-9A-Fa-f\s]+)>/

// PDF literal strings may escape characters: "\055" (octal) or "\-" both mean "-".
// PDF editors that re-save a file often write the ID as RP\055XXXXXXXX.
function unescapePdfStrings(text: string): string {
  return text.replace(/\\([0-7]{1,3}|.)/g, (_, esc: string) =>
    /^[0-7]+$/.test(esc) ? String.fromCharCode(parseInt(esc, 8) & 0xff) : esc,
  )
}

// /Subject can also be a hex string, plain or UTF-16BE with a FEFF byte-order mark.
function decodeHexSubject(text: string): string | null {
  const m = text.match(SUBJECT_HEX_RE)
  if (!m) return null
  const hex = m[1].replace(/\s+/g, '')
  const bytes: number[] = []
  for (let i = 0; i + 1 < hex.length; i += 2) bytes.push(parseInt(hex.slice(i, i + 2), 16))
  if (bytes[0] === 0xfe && bytes[1] === 0xff) {
    let s = ''
    for (let i = 2; i + 1 < bytes.length; i += 2) s += String.fromCharCode((bytes[i] << 8) | bytes[i + 1])
    return s
  }
  return String.fromCharCode(...bytes)
}

// certgen writes the ID into the uncompressed PDF metadata (/Subject) and the footer.
export function findCertId(buf: ArrayBuffer): string | null {
  const raw = new TextDecoder('latin1').decode(buf)
  const unescaped = unescapePdfStrings(raw)
  for (const text of [raw, unescaped]) {
    const subject = text.match(SUBJECT_RE)
    if (subject) return subject[1]
  }
  const hexSubject = decodeHexSubject(raw)?.match(ANY_RE)
  if (hexSubject) return hexSubject[0]
  for (const text of [raw, unescaped]) {
    const any = text.match(ANY_RE)
    if (any) return any[0]
  }
  return null
}

export function cleanCertId(input: string): string {
  return input.trim().toUpperCase().replace(/\s+/g, '')
}

export function isPdf(buf: ArrayBuffer): boolean {
  const head = new Uint8Array(buf.slice(0, 5))
  return String.fromCharCode(...head) === '%PDF-'
}
