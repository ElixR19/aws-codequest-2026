// Thin client for the API in PLAN.md §6. Same paths, bodies and fields; no invented endpoints.
import { config } from './config'
import { getIdToken, logout } from './auth'
import { mockCall } from './mocks'
import type {
  AuditEntry,
  Certificate,
  EventItem,
  IssueResult,
  NewEvent,
  Recipient,
  VerifyResult,
} from './types'

export class ApiError extends Error {
  status: number
  code: string
  constructor(status: number, code: string, message: string) {
    super(message)
    this.status = status
    this.code = code
  }
}

function onUnauthorized(): void {
  void logout().finally(() => {
    if (!window.location.pathname.startsWith('/login')) {
      window.location.assign('/login?expired=1')
    }
  })
}

async function call<T>(method: 'GET' | 'POST', path: string, body?: unknown, auth = false): Promise<T> {
  if (config.useMocks) return mockCall<T>(method, path, body)

  const headers: Record<string, string> = {}
  if (body !== undefined) headers['content-type'] = 'application/json'
  if (auth) {
    const token = await getIdToken()
    if (!token) {
      onUnauthorized()
      throw new ApiError(401, 'UNAUTHORIZED', 'Your session expired. Sign in again.')
    }
    headers.authorization = `Bearer ${token}`
  }

  let res: Response
  try {
    res = await fetch(`${config.apiUrl}${path}`, {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    })
  } catch {
    throw new ApiError(0, 'NETWORK', "Couldn't reach the server. Check your connection and try again.")
  }

  const text = await res.text()
  let data: unknown = null
  try {
    data = text ? JSON.parse(text) : null
  } catch {
    data = null
  }

  if (!res.ok) {
    const errObj = (data as { error?: { code?: string; message?: string }; message?: string } | null) ?? null
    const code = errObj?.error?.code ?? (res.status === 401 ? 'UNAUTHORIZED' : 'INTERNAL')
    let message = errObj?.error?.message ?? errObj?.message ?? `Request failed (${res.status}).`
    if (res.status === 401 && auth) {
      onUnauthorized()
      message = 'Your session expired. Sign in again.'
    }
    if (code === 'NOT_ISSUER') message = 'Your account is not an issuer. Ask an organiser to add you to the issuers group.'
    if (res.status === 429) message = 'Too many requests. Wait a moment and try again.'
    throw new ApiError(res.status, code, message)
  }
  return data as T
}

const enc = encodeURIComponent

export const api = {
  // Public
  verifyGet: (certId: string) => call<VerifyResult>('GET', `/verify/${enc(certId)}`),
  verifyPost: (body: { certId?: string; sha256: string }) => call<VerifyResult>('POST', '/verify', body),
  nameCheck: (certId: string, name: string) =>
    call<{ match: boolean }>('POST', `/verify/${enc(certId)}/name-check`, { name }),
  publicKeyUrl: () => `${config.apiUrl}/public-key`,

  // Issuer (Bearer ID token)
  listEvents: () => call<{ events: EventItem[] }>('GET', '/issuer/events', undefined, true),
  createEvent: (body: NewEvent) => call<{ event: EventItem }>('POST', '/issuer/events', body, true),
  issue: (eventId: string, recipients: Recipient[], sendEmail: boolean) =>
    call<IssueResult>('POST', `/issuer/events/${enc(eventId)}/certificates`, { recipients, sendEmail }, true),
  listCertificates: (eventId: string) =>
    call<{ certificates: Certificate[] }>('GET', `/issuer/events/${enc(eventId)}/certificates`, undefined, true),
  downloadUrl: (certId: string) =>
    call<{ url: string }>('GET', `/issuer/certificates/${enc(certId)}/download`, undefined, true),
  revoke: (certId: string, reason: string) =>
    call<{ certId: string; status: string; revokedAt: string }>(
      'POST',
      `/issuer/certificates/${enc(certId)}/revoke`,
      { reason },
      true,
    ),
  audit: (eventId: string) =>
    call<{ entries: AuditEntry[] }>('GET', `/issuer/events/${enc(eventId)}/audit`, undefined, true),
}
