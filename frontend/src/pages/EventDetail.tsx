import { useCallback, useEffect, useMemo, useState, type FormEvent } from 'react'
import { Link, useLocation, useParams } from 'react-router-dom'
import { CertBadge, EmailStatus, ErrorBox, RequireAuth, Spinner } from '../components'
import { api, ApiError } from '../lib/api'
import type { Me } from '../lib/auth'
import { verifyLink } from '../lib/config'
import { chunk, CSV_TEMPLATE, parseRecipientsCsv, type CsvRow } from '../lib/csv'
import { errorMessage, formatDate, formatDateTime } from '../lib/format'
import type { AuditEntry, Certificate, EventItem } from '../lib/types'
import { IssuerBar, NotIssuerNote } from './Dashboard'

export default function EventDetail() {
  return <RequireAuth>{(me) => <EventInner me={me} />}</RequireAuth>
}

function EventInner({ me }: { me: Me }) {
  const { eventId = '' } = useParams()
  const location = useLocation()
  const [event, setEvent] = useState<EventItem | null>((location.state as { event?: EventItem } | null)?.event ?? null)
  const [eventError, setEventError] = useState<string | null>(null)
  const [tab, setTab] = useState<'certs' | 'audit'>('certs')
  const [certs, setCerts] = useState<Certificate[] | null>(null)
  const [certsError, setCertsError] = useState<string | null>(null)

  // There is no single-event route in §6, so find it in the list.
  useEffect(() => {
    api
      .listEvents()
      .then((r) => {
        const found = r.events.find((e) => e.eventId === eventId)
        if (found) setEvent(found)
        else setEventError('This event does not exist or belongs to another issuer.')
      })
      .catch((e) => setEventError(errorMessage(e)))
  }, [eventId])

  const loadCerts = useCallback(() => {
    setCertsError(null)
    api
      .listCertificates(eventId)
      .then((r) => setCerts(r.certificates))
      .catch((e) => setCertsError(errorMessage(e)))
  }, [eventId])

  useEffect(loadCerts, [loadCerts])

  const stats = useMemo(() => {
    const list = certs ?? []
    return {
      total: list.length,
      revoked: list.filter((c) => c.status === 'REVOKED').length,
      sent: list.filter((c) => c.emailStatus === 'SENT').length,
      notSent: list.filter((c) => c.emailStatus === 'FAILED' || c.emailStatus === 'SKIPPED').length,
    }
  }, [certs])

  return (
    <>
      <IssuerBar me={me} />
      <main className="container stack" style={{ gap: 20 }}>
        <Link to="/dashboard" className="small">← All events</Link>
        {eventError && !event && <ErrorBox message={eventError} />}
        {!event && !eventError && <Spinner label="Loading event…" />}
        {event && (
          <div>
            <p className="small muted">
              Event · {formatDate(event.date)} · <span className="mono">{event.eventId}</span>
            </p>
            <h1 style={{ fontSize: 30, marginTop: 4 }}>{event.name}</h1>
            <p className="muted small" style={{ marginTop: 4 }}>
              {event.issuerOrg}
              {event.description ? ` · ${event.description}` : ''}
            </p>
          </div>
        )}

        <NotIssuerNote me={me} />

        <div className="stat-grid">
          <div className="card stat"><p className="label">Issued</p><p className="value">{certs ? stats.total : '–'}</p></div>
          <div className="card stat"><p className="label">Emailed</p><p className="value">{certs ? stats.sent : '–'}</p></div>
          <div className="card stat"><p className="label">Not emailed</p><p className="value">{certs ? stats.notSent : '–'}</p></div>
          <div className="card stat"><p className="label">Revoked</p><p className="value">{certs ? stats.revoked : '–'}</p></div>
        </div>

        <div className="tabs" role="tablist">
          <button className="tab" role="tab" aria-selected={tab === 'certs'} onClick={() => setTab('certs')}>Certificates</button>
          <button className="tab" role="tab" aria-selected={tab === 'audit'} onClick={() => setTab('audit')}>Audit log</button>
        </div>

        {tab === 'certs' ? (
          <>
            <IssuePanel eventId={eventId} onIssued={loadCerts} />
            {certsError && <ErrorBox message={certsError} onRetry={loadCerts} />}
            {!certs && !certsError && <Spinner label="Loading certificates…" />}
            {certs && <CertTable certs={certs} onChanged={loadCerts} />}
          </>
        ) : (
          <AuditTab eventId={eventId} />
        )}
      </main>
    </>
  )
}

/* ---------------- Issue from CSV ---------------- */

interface RunResult {
  issued: number
  failed: { name: string; error: string }[]
}

function IssuePanel({ eventId, onIssued }: { eventId: string; onIssued: () => void }) {
  const [rows, setRows] = useState<CsvRow[] | null>(null)
  const [fileName, setFileName] = useState('')
  const [parseError, setParseError] = useState<string | null>(null)
  const [sendEmail, setSendEmail] = useState(true)
  const [progress, setProgress] = useState<{ done: number; total: number } | null>(null)
  const [result, setResult] = useState<RunResult | null>(null)

  const valid = rows?.filter((r) => !r.error) ?? []
  const invalid = rows?.filter((r) => r.error) ?? []
  const running = progress !== null && result === null

  async function onFile(file: File) {
    setResult(null)
    setProgress(null)
    setFileName(file.name)
    const text = await file.text()
    const parsed = parseRecipientsCsv(text)
    setParseError(parsed.error)
    setRows(parsed.error ? null : parsed.rows)
  }

  async function run() {
    const batches = chunk(valid, 10)
    const failed: { name: string; error: string }[] = invalid.map((r) => ({ name: r.name || `Line ${r.line}`, error: r.error ?? '' }))
    let issued = 0
    setResult(null)
    setProgress({ done: 0, total: valid.length })
    for (const batch of batches) {
      try {
        const res = await api.issue(
          eventId,
          batch.map((r) => (r.email ? { name: r.name, email: r.email } : { name: r.name })),
          sendEmail,
        )
        issued += res.issued.length
        failed.push(...res.failed)
      } catch (e) {
        failed.push(...batch.map((r) => ({ name: r.name, error: errorMessage(e) })))
        if (e instanceof ApiError && (e.status === 401 || e.status === 403)) break
      }
      setProgress((p) => (p ? { ...p, done: Math.min(p.total, p.done + batch.length) } : p))
    }
    setResult({ issued, failed })
    setRows(null)
    onIssued()
  }

  const templateHref = `data:text/csv;charset=utf-8,${encodeURIComponent(CSV_TEMPLATE)}`

  return (
    <section className="card stack" style={{ gap: 14 }}>
      <div className="row between">
        <div>
          <h2 style={{ fontSize: 18 }}>Issue certificates</h2>
          <p className="small muted">Upload a CSV with the columns name,email. Email is optional. Use made-up data only.</p>
        </div>
        <div className="row">
          <a className="btn btn-sm" href={templateHref} download="realpaper-template.csv">Download CSV template</a>
          <label className="btn btn-sm btn-primary" style={{ cursor: running ? 'not-allowed' : 'pointer' }}>
            Upload CSV
            <input
              type="file"
              accept=".csv,text/csv"
              className="sr-only"
              disabled={running}
              onChange={(e) => {
                const f = e.target.files?.[0]
                if (f) void onFile(f)
                e.target.value = ''
              }}
            />
          </label>
        </div>
      </div>

      {parseError && <div className="alert alert-error">{fileName}: {parseError}</div>}

      {rows && (
        <>
          <p className="small">
            <b>{fileName}</b> · {valid.length} ready
            {invalid.length > 0 && <span style={{ color: '#991b1b' }}> · {invalid.length} with problems (they'll be skipped)</span>}
          </p>
          <div className="table-wrap" style={{ maxHeight: 280, overflowY: 'auto', border: '1px solid var(--line)', borderRadius: 10 }}>
            <table className="t">
              <thead>
                <tr><th style={{ width: '10%' }}>Line</th><th style={{ width: '32%' }}>Name</th><th style={{ width: '33%' }}>Email</th><th style={{ width: '25%' }}>Check</th></tr>
              </thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={r.line} className={r.error ? 'row-bad' : undefined}>
                    <td className="muted">{r.line}</td>
                    <td>{r.name || <span className="muted">(empty)</span>}</td>
                    <td>{r.email || <span className="muted">none</span>}</td>
                    <td className="small">{r.error ? <span style={{ color: '#991b1b' }}>{r.error}</span> : <span style={{ color: '#166534' }}>OK</span>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="row between">
            <label className="check">
              <input type="checkbox" checked={sendEmail} onChange={(e) => setSendEmail(e.target.checked)} />
              Email each certificate (SES sandbox only delivers to verified addresses)
            </label>
            <div className="row">
              <button className="btn" onClick={() => setRows(null)} disabled={running}>Cancel</button>
              <button className="btn btn-primary" onClick={run} disabled={running || valid.length === 0}>
                Issue {valid.length} {valid.length === 1 ? 'certificate' : 'certificates'}
              </button>
            </div>
          </div>
        </>
      )}

      {progress && (
        <div className="stack" style={{ gap: 8 }}>
          <div className="row between small">
            <span>{result ? 'Done' : 'Signing with AWS KMS…'}</span>
            <span className="muted">{progress.done} of {progress.total}</span>
          </div>
          <div className="progress" role="progressbar" aria-valuemin={0} aria-valuemax={progress.total} aria-valuenow={progress.done}>
            <div style={{ width: `${progress.total ? (progress.done / progress.total) * 100 : 100}%` }} />
          </div>
        </div>
      )}

      {result && (
        <div className={result.failed.length ? 'alert alert-info' : 'alert alert-ok'}>
          Issued {result.issued} {result.issued === 1 ? 'certificate' : 'certificates'}.
          {result.failed.length > 0 && (
            <>
              {' '}{result.failed.length} failed:
              <ul style={{ margin: '6px 0 0', paddingLeft: 18 }}>
                {result.failed.slice(0, 20).map((f, i) => (
                  <li key={i}>{f.name}: {f.error}</li>
                ))}
              </ul>
            </>
          )}
        </div>
      )}
    </section>
  )
}

/* ---------------- Certificates table ---------------- */

function CertTable({ certs, onChanged }: { certs: Certificate[]; onChanged: () => void }) {
  const [query, setQuery] = useState('')
  const [copied, setCopied] = useState<string | null>(null)
  const [busyId, setBusyId] = useState<string | null>(null)
  const [rowError, setRowError] = useState<string | null>(null)
  const [revoking, setRevoking] = useState<Certificate | null>(null)

  const shown = useMemo(() => {
    const q = query.trim().toLowerCase()
    if (!q) return certs
    return certs.filter((c) => c.name.toLowerCase().includes(q) || c.certId.toLowerCase().includes(q))
  }, [certs, query])

  async function download(c: Certificate) {
    setRowError(null)
    setBusyId(c.certId)
    const win = window.open('', '_blank')
    try {
      const { url } = await api.downloadUrl(c.certId)
      if (win) win.location.href = url
      else window.location.assign(url)
    } catch (e) {
      win?.close()
      setRowError(`${c.certId}: ${errorMessage(e)}`)
    } finally {
      setBusyId(null)
    }
  }

  async function copy(c: Certificate) {
    try {
      await navigator.clipboard.writeText(verifyLink(c.certId))
      setCopied(c.certId)
      setTimeout(() => setCopied((x) => (x === c.certId ? null : x)), 1600)
    } catch {
      setRowError("Couldn't copy. Your browser blocked the clipboard.")
    }
  }

  if (certs.length === 0) {
    return (
      <div className="card empty">
        <h3>No certificates yet</h3>
        <p>Upload a CSV above to issue the first batch.</p>
      </div>
    )
  }

  return (
    <section className="stack" style={{ gap: 12 }}>
      <div className="row between">
        <h2 style={{ fontSize: 18 }}>Certificates</h2>
        <input className="input" style={{ maxWidth: 260 }} placeholder="Search name or ID" value={query}
          onChange={(e) => setQuery(e.target.value)} aria-label="Search certificates" />
      </div>
      {rowError && <ErrorBox message={rowError} />}
      <div className="card card-tight table-wrap">
        <table className="t" style={{ minWidth: 820 }}>
          <thead>
            <tr>
              <th style={{ width: '16%' }}>Certificate ID</th>
              <th style={{ width: '18%' }}>Name</th>
              <th style={{ width: '12%' }}>Status</th>
              <th style={{ width: '20%' }}>Email</th>
              <th style={{ width: '14%' }}>Issued</th>
              <th style={{ width: '20%' }}>Actions</th>
            </tr>
          </thead>
          <tbody>
            {shown.map((c) => (
              <tr key={c.certId}>
                <th scope="row" className="mono small">
                  <Link to={`/verify/${c.certId}`} target="_blank" rel="noreferrer">{c.certId}</Link>
                </th>
                <td>{c.name}</td>
                <td>
                  <CertBadge status={c.status} />
                  {c.status === 'REVOKED' && c.revokeReason && <p className="tiny muted" style={{ marginTop: 4 }}>{c.revokeReason}</p>}
                </td>
                <td><EmailStatus status={c.emailStatus} /></td>
                <td className="small muted">{formatDateTime(c.issuedAt)}</td>
                <td>
                  <div className="row" style={{ gap: 6 }}>
                    <button className="btn btn-sm" onClick={() => download(c)} disabled={busyId === c.certId}>
                      {busyId === c.certId ? '…' : 'Download'}
                    </button>
                    <button className="btn btn-sm" onClick={() => copy(c)}>{copied === c.certId ? 'Copied' : 'Copy link'}</button>
                    {c.status === 'ISSUED' && (
                      <button className="btn btn-sm btn-danger" onClick={() => setRevoking(c)}>Revoke</button>
                    )}
                  </div>
                </td>
              </tr>
            ))}
            {shown.length === 0 && (
              <tr><td colSpan={6} className="muted small">No certificates match "{query}".</td></tr>
            )}
          </tbody>
        </table>
      </div>
      {revoking && (
        <RevokeDialog
          cert={revoking}
          onClose={() => setRevoking(null)}
          onDone={() => {
            setRevoking(null)
            onChanged()
          }}
        />
      )}
    </section>
  )
}

function RevokeDialog({ cert, onClose, onDone }: { cert: Certificate; onClose: () => void; onDone: () => void }) {
  const [reason, setReason] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && !busy && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [busy, onClose])

  async function submit(e: FormEvent) {
    e.preventDefault()
    const r = reason.trim()
    if (r.length < 3 || r.length > 200) {
      setError('Give a reason of 3 to 200 characters. Verifiers will see it.')
      return
    }
    setBusy(true)
    setError(null)
    try {
      await api.revoke(cert.certId, r)
      onDone()
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) {
        onDone()
        return
      }
      setError(errorMessage(err))
      setBusy(false)
    }
  }

  return (
    <div className="modal-backdrop" onClick={() => !busy && onClose()}>
      <form className="modal" role="dialog" aria-modal="true" aria-labelledby="revoke-title"
        onClick={(e) => e.stopPropagation()} onSubmit={submit}>
        <h2 id="revoke-title" style={{ fontSize: 20 }}>Revoke {cert.certId}?</h2>
        <p className="small muted">
          Anyone who checks this certificate will see <b>Revoked</b> with your reason. This can't be undone.
        </p>
        <label className="field">
          Reason
          <textarea className="input" autoFocus value={reason} maxLength={200}
            onChange={(e) => setReason(e.target.value)} placeholder="Issued to the wrong person" />
        </label>
        {error && <p className="field-error">{error}</p>}
        <div className="row" style={{ justifyContent: 'flex-end' }}>
          <button type="button" className="btn" onClick={onClose} disabled={busy}>Cancel</button>
          <button className="btn btn-danger" disabled={busy}>{busy ? 'Revoking…' : 'Revoke certificate'}</button>
        </div>
      </form>
    </div>
  )
}

/* ---------------- Audit ---------------- */

const ACTIONS: Record<string, string> = {
  EVENT_CREATED: 'Event created',
  CERT_ISSUED: 'Certificate issued',
  CERT_REVOKED: 'Certificate revoked',
  EMAIL_FAILED: 'Email not sent',
}

function AuditTab({ eventId }: { eventId: string }) {
  const [entries, setEntries] = useState<AuditEntry[] | null>(null)
  const [error, setError] = useState<string | null>(null)

  const load = useCallback(() => {
    setError(null)
    setEntries(null)
    api
      .audit(eventId)
      .then((r) => setEntries(r.entries))
      .catch((e) => setError(errorMessage(e)))
  }, [eventId])

  useEffect(load, [load])

  if (error) return <ErrorBox message={error} onRetry={load} />
  if (!entries) return <Spinner label="Loading the audit log…" />
  if (entries.length === 0) {
    return (
      <div className="card empty">
        <h3>Nothing logged yet</h3>
        <p>Every create, issue and revoke for this event is recorded here.</p>
      </div>
    )
  }
  return (
    <div className="card card-tight table-wrap">
      <table className="t" style={{ minWidth: 640 }}>
        <thead>
          <tr>
            <th style={{ width: '20%' }}>Time</th>
            <th style={{ width: '20%' }}>Action</th>
            <th style={{ width: '18%' }}>Certificate</th>
            <th style={{ width: '22%' }}>By</th>
            <th style={{ width: '20%' }}>Details</th>
          </tr>
        </thead>
        <tbody>
          {entries.map((e, i) => (
            <tr key={`${e.at}-${i}`}>
              <td className="small">{formatDateTime(e.at)}</td>
              <td>{ACTIONS[e.action] ?? e.action}</td>
              <td className="mono small">{e.certId ?? '—'}</td>
              <td className="small">{e.actor}</td>
              <td className="small muted">{e.reason ?? ''}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
