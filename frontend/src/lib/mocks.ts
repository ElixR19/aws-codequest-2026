// VITE_USE_MOCKS=true: answers with the example JSON from PLAN.md §6 (made-up data only).
import type { VerifyResult } from './types'

const genuine: VerifyResult = {
  status: 'GENUINE',
  reason: null,
  fileChecked: false,
  certId: 'RP-7KQ2MX9A',
  event: { name: 'HackFest 2026 Participation', date: '2026-12-13', issuerOrg: 'KIIT Coding Club' },
  holderInitials: 'A. R.',
  issuedAt: '2026-12-13T09:15:02Z',
  revokedAt: null,
  revokeReason: null,
  signature: {
    valid: true,
    algorithm: 'ECDSA_SHA_256',
    keyAlias: 'alias/realpaper-signing',
    signedPayload: 'RP1|RP-7KQ2MX9A|EV-K3P9QZ|9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08|2026-12-13T09:15:02Z',
    signatureB64: 'MEUCIQDmockmockmockmockmockmockmockmockmockmockmockAiBmockmockmockmockmockmockmockmockmockmock',
  },
}

const notFound = (certId: string | null): VerifyResult => ({
  status: 'NOT_FOUND', reason: null, fileChecked: false, certId, event: null, holderInitials: null,
  issuedAt: null, revokedAt: null, revokeReason: null, signature: null,
})

export async function mockCall<T>(method: string, path: string, body?: unknown): Promise<T> {
  await new Promise((r) => setTimeout(r, 400))
  const b = (body ?? {}) as Record<string, unknown>
  if (method === 'GET' && path.startsWith('/verify/')) {
    const id = decodeURIComponent(path.split('/')[2])
    return (id === 'RP-7KQ2MX9A' ? genuine : notFound(id)) as T
  }
  if (method === 'POST' && path === '/verify') {
    const id = (b.certId as string | undefined) ?? 'RP-7KQ2MX9A'
    if (id !== 'RP-7KQ2MX9A') return notFound(id) as T
    return { ...genuine, fileChecked: true } as T
  }
  if (path.endsWith('/name-check')) {
    const n = String(b.name ?? '').toLowerCase().replace(/[^a-z ]/g, '').replace(/\s+/g, ' ').trim()
    return { match: n === 'ananya rao' } as T
  }
  if (path === '/issuer/events' && method === 'GET') {
    return { events: [{ eventId: 'EV-K3P9QZ', name: 'HackFest 2026 Participation', date: '2026-12-13',
      issuerOrg: 'KIIT Coding Club', description: 'For participating in the 12-hour hackathon',
      certCount: 1, createdAt: '2026-12-13T07:30:00Z' }] } as T
  }
  if (path === '/issuer/events' && method === 'POST') {
    return { event: { ...b, eventId: 'EV-MOCK22', certCount: 0, createdAt: new Date().toISOString() } } as T
  }
  if (path.endsWith('/certificates') && method === 'GET') {
    return { certificates: [{ certId: 'RP-7KQ2MX9A', name: 'Ananya Rao', email: 'ananya.rao@example.com',
      initials: 'A. R.', status: 'ISSUED', issuedAt: '2026-12-13T09:15:02Z', emailStatus: 'SENT',
      revokedAt: null, revokeReason: null }] } as T
  }
  if (path.endsWith('/certificates') && method === 'POST') {
    const recipients = (b.recipients as { name: string }[]) ?? []
    return { issued: recipients.map((r, i) => ({ certId: `RP-MOCK${String(i).padStart(4, '2')}`, name: r.name,
      initials: 'X. X.', sha256: '0'.repeat(64), emailStatus: 'SKIPPED', verifyUrl: '' })), failed: [] } as T
  }
  if (path.endsWith('/download')) return { url: 'about:blank' } as T
  if (path.endsWith('/revoke')) return { certId: 'RP-7KQ2MX9A', status: 'REVOKED', revokedAt: new Date().toISOString() } as T
  if (path.endsWith('/audit')) {
    return { entries: [{ at: '2026-12-13T07:30:00Z', action: 'EVENT_CREATED', actor: 'issuer@example.com', certId: null, reason: null }] } as T
  }
  throw new Error(`No mock for ${method} ${path}`)
}
