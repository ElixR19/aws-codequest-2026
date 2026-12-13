// Shapes from PLAN.md §6. Keep in sync with the contract, not with guesses.

export type VerifyStatus = 'GENUINE' | 'MODIFIED' | 'REVOKED' | 'NOT_FOUND'

export interface VerifyResult {
  status: VerifyStatus
  reason: string | null
  fileChecked: boolean
  certId: string | null
  event: { name: string; date: string; issuerOrg: string } | null
  holderInitials: string | null
  issuedAt: string | null
  revokedAt: string | null
  revokeReason: string | null
  signature: {
    valid: boolean
    algorithm: string
    keyAlias: string
    signedPayload: string
    signatureB64: string
  } | null
}

export interface EventItem {
  eventId: string
  name: string
  date: string
  issuerOrg: string
  description: string
  certCount: number
  createdAt: string
}

export interface NewEvent {
  name: string
  date: string
  issuerOrg: string
  description: string
}

export interface Certificate {
  certId: string
  name: string
  email: string | null
  initials: string
  status: 'ISSUED' | 'REVOKED'
  issuedAt: string
  emailStatus: string
  revokedAt: string | null
  revokeReason: string | null
}

export interface Recipient {
  name: string
  email?: string
}

export interface IssueResult {
  issued: {
    certId: string
    name: string
    initials: string
    sha256: string
    emailStatus: string
    verifyUrl: string
  }[]
  failed: { name: string; error: string }[]
}

export interface AuditEntry {
  at: string
  action: string
  actor: string
  certId?: string | null
  reason?: string | null
  [key: string]: unknown
}
