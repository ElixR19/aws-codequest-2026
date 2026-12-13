import { useEffect, useState, type ReactNode } from 'react'
import { Link, Navigate, useLocation } from 'react-router-dom'
import { getMe, type Me } from './lib/auth'
import { formatDate, formatDateTime } from './lib/format'
import type { VerifyResult } from './lib/types'

export function ShieldIcon({ size = 26, color = '#1E40AF' }: { size?: number; color?: string }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke={color} strokeWidth="2"
      strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z" />
      <path d="M9 12l2 2 4-4" />
    </svg>
  )
}

export function TopBar({ right }: { right?: ReactNode }) {
  return (
    <header className="topbar">
      <div className="topbar-inner">
        <Link to="/" className="brand" aria-label="Real Paper home">
          <ShieldIcon />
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

const ICONS: Record<VerifyResult['status'], ReactNode> = {
  GENUINE: (
    <svg width="34" height="34" viewBox="0 0 24 24" fill="none" stroke="#15803D" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <circle cx="12" cy="12" r="9" /><path d="M8 12l3 3 5-6" />
    </svg>
  ),
  MODIFIED: (
    <svg width="34" height="34" viewBox="0 0 24 24" fill="none" stroke="#B91C1C" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M12 4l9 16H3z" /><path d="M12 10v4" /><path d="M12 17h.01" />
    </svg>
  ),
  REVOKED: (
    <svg width="34" height="34" viewBox="0 0 24 24" fill="none" stroke="#B45309" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <circle cx="12" cy="12" r="9" /><path d="M6 6l12 12" />
    </svg>
  ),
  NOT_FOUND: (
    <svg width="34" height="34" viewBox="0 0 24 24" fill="none" stroke="#475569" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <circle cx="12" cy="12" r="9" /><path d="M9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.6.3-1 .8-1 1.5" /><path d="M12 17h.01" />
    </svg>
  ),
}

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
  return (
    <section className={`status status-${result.status}`} aria-live="polite">
      <div className="status-icon">{ICONS[result.status]}</div>
      <p className="status-title">{TITLES[result.status]}</p>
      <p className="status-line">{line}</p>
      {sub && <p className="status-sub">{sub}</p>}
    </section>
  )
}

export function CertBadge({ status }: { status: string }) {
  if (status === 'REVOKED') return <span className="badge badge-amber">Revoked</span>
  if (status === 'ISSUED') return <span className="badge badge-green">Issued</span>
  return <span className="badge badge-grey">{status}</span>
}

export function EmailStatus({ status }: { status: string }) {
  if (status === 'SENT') return <span className="small" style={{ color: '#166534' }}>Sent</span>
  if (status === 'FAILED') return <span className="small muted">Email not sent (SES sandbox)</span>
  if (status === 'SKIPPED') return <span className="small muted">Not emailed</span>
  return <span className="small muted">{status}</span>
}
