// Everything here runs in the browser. The PDF is never uploaded.

export const CERT_ID_RE = /^RP-[A-HJ-NP-Z2-9]{8}$/

export async function sha256Hex(buf: ArrayBuffer): Promise<string> {
  const digest = await crypto.subtle.digest('SHA-256', buf)
  return Array.from(new Uint8Array(digest), (b) => b.toString(16).padStart(2, '0')).join('')
}

// certgen writes the ID into the uncompressed PDF metadata (/Subject) and the footer.
export function findCertId(buf: ArrayBuffer): string | null {
  const text = new TextDecoder('latin1').decode(buf)
  const subject = text.match(/\/Subject\s*\((RP-[A-HJ-NP-Z2-9]{8})\)/)
  if (subject) return subject[1]
  const any = text.match(/RP-[A-HJ-NP-Z2-9]{8}/)
  return any ? any[0] : null
}

export function cleanCertId(input: string): string {
  return input.trim().toUpperCase().replace(/\s+/g, '')
}

export function isPdf(buf: ArrayBuffer): boolean {
  const head = new Uint8Array(buf.slice(0, 5))
  return String.fromCharCode(...head) === '%PDF-'
}
