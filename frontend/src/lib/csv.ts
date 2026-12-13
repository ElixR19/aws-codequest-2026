// Parses a name,email CSV in the browser and checks each row against the API's rules (§6).

export interface CsvRow {
  line: number
  name: string
  email: string
  error: string | null
}

const NAME_RE = /^[\p{L} .'-]{2,60}$/u
const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/
export const MAX_ROWS = 500

export const CSV_TEMPLATE = 'name,email\nAnanya Rao,ananya.rao@example.com\nRohan Mehta,rohan.mehta@example.com\n'

function splitCsv(text: string): string[][] {
  const rows: string[][] = []
  let row: string[] = []
  let cell = ''
  let quoted = false
  for (let i = 0; i < text.length; i++) {
    const ch = text[i]
    if (quoted) {
      if (ch === '"' && text[i + 1] === '"') {
        cell += '"'
        i++
      } else if (ch === '"') {
        quoted = false
      } else {
        cell += ch
      }
    } else if (ch === '"') {
      quoted = true
    } else if (ch === ',') {
      row.push(cell)
      cell = ''
    } else if (ch === '\n' || ch === '\r') {
      if (ch === '\r' && text[i + 1] === '\n') i++
      row.push(cell)
      rows.push(row)
      row = []
      cell = ''
    } else {
      cell += ch
    }
  }
  if (cell !== '' || row.length) {
    row.push(cell)
    rows.push(row)
  }
  return rows.filter((r) => r.some((c) => c.trim() !== ''))
}

export function parseRecipientsCsv(text: string): { rows: CsvRow[]; error: string | null } {
  const raw = splitCsv(text.replace(/^﻿/, ''))
  if (raw.length === 0) return { rows: [], error: 'The file is empty.' }

  const header = raw[0].map((h) => h.trim().toLowerCase())
  let nameCol = header.indexOf('name')
  let emailCol = header.indexOf('email')
  let start = 1
  if (nameCol === -1) {
    nameCol = 0
    emailCol = raw[0].length > 1 ? 1 : -1
    start = 0
  }

  const body = raw.slice(start)
  if (body.length === 0) return { rows: [], error: 'The file has a header but no rows.' }
  if (body.length > MAX_ROWS) return { rows: [], error: `Up to ${MAX_ROWS} rows per upload.` }

  const rows = body.map((cells, i): CsvRow => {
    const name = (cells[nameCol] ?? '').trim().replace(/\s+/g, ' ')
    const email = emailCol >= 0 ? (cells[emailCol] ?? '').trim() : ''
    let error: string | null = null
    if (!NAME_RE.test(name)) error = 'Name must be 2-60 letters, spaces or . \' -'
    else if (email && !EMAIL_RE.test(email)) error = 'Email looks invalid'
    return { line: i + start + 1, name, email, error }
  })
  return { rows, error: null }
}

export function chunk<T>(items: T[], size: number): T[][] {
  const out: T[][] = []
  for (let i = 0; i < items.length; i += size) out.push(items.slice(i, i + size))
  return out
}
