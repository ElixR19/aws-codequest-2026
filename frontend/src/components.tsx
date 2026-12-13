import { useEffect, useState, type ReactNode } from 'react'
import { Link, Navigate, useLocation } from 'react-router-dom'
import { getMe, type Me } from './lib/auth'
import { formatDate, formatDateTime } from './lib/format'
import type { VerifyResult } from './lib/types'
import { Tile, type Glyph, type TileColor } from './tiles'

const STATUS_TILE: Record<VerifyResult['status'], { color: TileColor; glyph: Glyph }> = {
  GENUINE: { color: 'green', glyph: 'check' },
  MODIFIED: { color: 'orange', glyph: 'split' },
  REVOKED: { color: 'pink', glyph: 'slash' },
  NOT_FOUND: { color: 'purple', glyph: 'ring' },
}

export function ArrowIcon() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M7 17L17 7M9 7h8v8" />
    </svg>
  )
}

export function TopBar({ right }: { right?: ReactNode }) {
  return (
    <header className="topbar">
      <div className="topbar-inner">
        <Link to="/" className="brand" aria-label="Real Paper home">
          {/* A mini certificate: white paper, colour lines, a green verified seal */}
          <svg className="brand-mark" width="26" height="26" viewBox="0 0 24 24" aria-hidden="true">
            <rect x="1.5" y="3.5" width="21" height="16" rx="3" fill="#fff" stroke="#111" strokeWidth="1.5"/>
            <rect x="5" y="7.2" width="9.5" height="2.2" rx="1.1" fill="#1A73FF"/>
            <rect x="5" y="11.2" width="6.5" height="1.7" rx="0.85" fill="#FF4F8B"/>
            <rect x="5" y="14.4" width="5" height="1.7" rx="0.85" fill="#FF6A13"/>
            <path d="M15.3 17.2v5.3l1.7-1.2 1.7 1.2v-5.3z" fill="#FF6A13" stroke="#111" strokeWidth="1" strokeLinejoin="round"/>
            <circle cx="17" cy="14.6" r="3.5" fill="#6BE45A" stroke="#111" strokeWidth="1.2"/>
            <path d="M15.4 14.7l1.1 1.1 2.1-2.2" fill="none" stroke="#111" strokeWidth="1.2" strokeLinecap="round" strokeLinejoin="round"/>
          </svg>
          Real Paper
        </Link>
        <div className="topbar-right">{right}</div>
      </div>
    </header>
  )
}

export function Spinner({ label = 'Loading…' }: { label?: string }) {
  return (
    <div className="center" role="status">
      <div className="spinner" aria-hidden="true" />
      <span>{label}</span>
    </div>
  )
}

export function ErrorBox({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="alert alert-error row between" role="alert">
      <span className="grow">{message}</span>
      {onRetry && (
        <button className="btn btn-sm" onClick={onRetry}>Try again</button>
      )}
    </div>
  )
}

/* ---------- Auth guard ---------- */

export function RequireAuth({ children }: { children: (me: Me) => ReactNode }) {
  const [state, setState] = useState<{ loading: boolean; me: Me | null }>({ loading: true, me: null })
  const location = useLocation()
  useEffect(() => {
    let alive = true
    getMe().then((me) => alive && setState({ loading: false, me }))
    return () => {
      alive = false
    }
  }, [])
  if (state.loading) return <Spinner label="Checking your sign-in…" />
  if (!state.me) return <Navigate to="/login" replace state={{ from: location.pathname }} />
  return <>{children(state.me)}</>
}

/* ---------- Status card ---------- */

const TITLES: Record<VerifyResult['status'], string> = {
  GENUINE: 'Genuine',
  MODIFIED: 'Modified',
  REVOKED: 'Revoked',
  NOT_FOUND: 'Not found',
}

function statusLine(r: VerifyResult): { line: string; sub?: string } {
  const ev = r.event
  switch (r.status) {
    case 'GENUINE':
      return {
        line: ev ? `Issued by ${ev.issuerOrg} for ${ev.name} on ${formatDate(ev.date)}.` : 'This certificate is genuine.',
        sub: r.fileChecked
          ? 'The file matches the signed record exactly.'
          : 'The record is genuine. Drop the PDF below to check the file itself.',
      }
    case 'MODIFIED':
      return r.reason === 'RECORD_SIGNATURE_INVALID'
        ? { line: "The stored record failed its signature check. Don't trust this certificate.", sub: 'Reason: record signature invalid' }
        : { line: 'This file was changed after it was issued. Do not trust it.', sub: 'Reason: the file fingerprint does not match' }
    case 'REVOKED':
      return {
        line: `Withdrawn by the issuer${r.revokedAt ? ` on ${formatDateTime(r.revokedAt)}` : ''}.`,
        sub: r.revokeReason ? `Reason: ${r.revokeReason}` : undefined,
      }
    case 'NOT_FOUND':
      return { line: 'No certificate with this ID or fingerprint was ever issued by Real Paper.' }
  }
}

export function StatusCard({ result }: { result: VerifyResult }) {
  const { line, sub } = statusLine(result)
  const tile = STATUS_TILE[result.status]
  return (
    <section className={`status status-${result.status}`} aria-live="polite">
      <Tile color={tile.color} glyph={tile.glyph} size={76} />
      <div className="status-body">
        <p className="status-title">{TITLES[result.status]}</p>
        <p className="status-line">{line}</p>
        {sub && <p className="status-sub">{sub}</p>}
      </div>
    </section>
  )
}

export function CertBadge({ status }: { status: string }) {
  if (status === 'REVOKED') return <span className="badge badge-amber">Revoked</span>
  if (status === 'ISSUED') return <span className="badge badge-green">Issued</span>
  return <span className="badge badge-grey">{status}</span>
}

export function EmailStatus({ status }: { status: string }) {
  if (status === 'SENT') return <span className="small ok-text">Sent</span>
  if (status === 'FAILED') return <span className="small muted">Email not sent (SES sandbox)</span>
  if (status === 'SKIPPED') return <span className="small muted">Not emailed</span>
  return <span className="small muted">{status}</span>
}
