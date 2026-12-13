import { useEffect, useRef, useState, type DragEvent, type FormEvent } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { ErrorBox, Spinner, StatusCard, TopBar } from '../components'
import { api } from '../lib/api'
import { CERT_ID_RE, cleanCertId, findCertId, isPdf, sha256Hex } from '../lib/hash'
import { errorMessage, formatDate, formatDateTime } from '../lib/format'
import type { VerifyResult } from '../lib/types'

const MAX_BYTES = 20 * 1024 * 1024

interface FileInfo {
  name: string
  sha256: string
  foundId: string | null
}

export default function Verify() {
  const { certId: rawUrlId } = useParams()
  const urlId = rawUrlId ? cleanCertId(rawUrlId) : null
  const navigate = useNavigate()

  const [result, setResult] = useState<VerifyResult | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [fileInfo, setFileInfo] = useState<FileInfo | null>(null)
  const [reload, setReload] = useState(0)
  const skipFetchFor = useRef<string | null>(null)

  // QR scan: /verify/RP-XXXXXXXX looks the record up straight away.
  useEffect(() => {
    if (!urlId) {
      setResult(null)
      setError(null)
      return
    }
    if (skipFetchFor.current === urlId) {
      skipFetchFor.current = null
      return
    }
    setFileInfo(null)
    if (!CERT_ID_RE.test(urlId)) {
      setResult(null)
      setError(`"${rawUrlId}" isn't a valid certificate ID. IDs look like RP-7KQ2MX9A.`)
      return
    }
    let alive = true
    setLoading(true)
    setError(null)
    api
      .verifyGet(urlId)
      .then((r) => alive && setResult(r))
      .catch((e) => alive && setError(errorMessage(e)))
      .finally(() => alive && setLoading(false))
    return () => {
      alive = false
    }
  }, [urlId, rawUrlId, reload])

  async function checkFile(file: File) {
    setError(null)
    if (file.size > MAX_BYTES) {
      setError('That file is over 20 MB. Choose the certificate PDF.')
      return
    }
    setLoading(true)
    try {
      const buf = await file.arrayBuffer()
      if (!isPdf(buf)) {
        setError("That file isn't a PDF. Choose the certificate PDF.")
        return
      }
      const sha256 = await sha256Hex(buf)
      const foundId = findCertId(buf)
      const certId = foundId ?? urlId ?? undefined
      const r = await api.verifyPost(certId ? { certId, sha256 } : { sha256 })
      setResult(r)
      setFileInfo({ name: file.name, sha256, foundId })
      const shownId = r.certId ?? certId
      if (shownId && shownId !== urlId) {
        skipFetchFor.current = shownId
        navigate(`/verify/${shownId}`, { replace: true })
      }
    } catch (e) {
      setError(errorMessage(e))
    } finally {
      setLoading(false)
    }
  }

  const shownId = result?.certId ?? urlId
  const hasRecord = !!result && result.status !== 'NOT_FOUND' && !!result.event

  return (
    <>
      <TopBar right={<Link className="btn btn-sm btn-ghost" to="/login">Issuer sign in</Link>} />
      <main className="narrow stack">
        {shownId ? (
          <div>
            <p className="small muted">Certificate ID</p>
            <h1 className="mono" style={{ fontSize: 20, fontWeight: 500, fontFamily: 'var(--mono)' }}>{shownId}</h1>
          </div>
        ) : (
          <div className="stack" style={{ gap: 6 }}>
            <h1 style={{ fontSize: 30 }}>Verify a certificate</h1>
            <p className="muted">Scan the QR code on a certificate, drop its PDF below, or type its ID.</p>
          </div>
        )}

        {loading && <Spinner label={fileInfo === null && !result ? 'Checking…' : 'Checking the signature…'} />}
        {error && <ErrorBox message={error} onRetry={urlId ? () => setReload((n) => n + 1) : undefined} />}

        {result && !loading && <StatusCard result={result} />}

        {result && !loading && hasRecord && result.event && (
          <>
            <dl className="kv">
              <div className="kv-row"><dt>Event</dt><dd>{result.event.name}</dd></div>
              <div className="kv-row"><dt>Issued by</dt><dd>{result.event.issuerOrg}</dd></div>
              <div className="kv-row"><dt>Event date</dt><dd>{formatDate(result.event.date)}</dd></div>
              <div className="kv-row"><dt>Holder</dt><dd>{result.holderInitials ?? '—'}</dd></div>
              {result.issuedAt && (
                <div className="kv-row"><dt>Issued on</dt><dd>{formatDateTime(result.issuedAt)}</dd></div>
              )}
            </dl>
            {result.signature?.valid && (
              <p className="row small" style={{ color: '#166534', gap: 8 }}>
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#15803D" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                  <rect x="5" y="11" width="14" height="9" rx="2" /><path d="M8 11V8a4 4 0 0 1 8 0v3" />
                </svg>
                Record signature verified with AWS KMS
              </p>
            )}
          </>
        )}

        {fileInfo && !loading && (
          <p className="tiny muted" style={{ wordBreak: 'break-all' }}>
            Checked file: {fileInfo.name} · SHA-256 <span className="mono">{fileInfo.sha256.slice(0, 12)}…{fileInfo.sha256.slice(-6)}</span>
            {!fileInfo.foundId && !urlId && ' · no certificate ID inside the file, so we looked it up by fingerprint'}
          </p>
        )}

        <DropZone
          onFile={checkFile}
          busy={loading}
          title={result && result.status === 'GENUINE' && !result.fileChecked ? 'Check the PDF itself' : 'Drop the certificate PDF'}
        />

        {hasRecord && result?.certId && <NameCheck key={result.certId} certId={result.certId} />}

        {result?.signature && (
          <details className="tech">
            <summary>Technical details</summary>
            <div className="tech-body">
              <p>Algorithm: {result.signature.algorithm} · key {result.signature.keyAlias}</p>
              <div>
                <p className="tiny muted">Signed payload</p>
                <p className="codebox">{result.signature.signedPayload}</p>
              </div>
              <div>
                <p className="tiny muted">Signature (base64, DER)</p>
                <p className="codebox">{result.signature.signatureB64}</p>
              </div>
              {fileInfo && (
                <div>
                  <p className="tiny muted">SHA-256 of your file (computed in your browser)</p>
                  <p className="codebox">{fileInfo.sha256}</p>
                </div>
              )}
              <a href={api.publicKeyUrl()} target="_blank" rel="noreferrer">View the public key</a>
            </div>
          </details>
        )}

        <ManualId current={urlId} />
      </main>
    </>
  )
}

function DropZone({ onFile, busy, title }: { onFile: (f: File) => void; busy: boolean; title: string }) {
  const [over, setOver] = useState(false)
  const inputRef = useRef<HTMLInputElement>(null)

  function onDrop(e: DragEvent<HTMLDivElement>) {
    e.preventDefault()
    setOver(false)
    const f = e.dataTransfer.files?.[0]
    if (f && !busy) onFile(f)
  }

  return (
    <div
      className={`drop${over ? ' over' : ''}`}
      onDragOver={(e) => {
        e.preventDefault()
        setOver(true)
      }}
      onDragLeave={() => setOver(false)}
      onDrop={onDrop}
    >
      <svg width="30" height="30" viewBox="0 0 24 24" fill="none" stroke="#1E40AF" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z" /><path d="M14 3v5h5" />
        <path d="M12 17v-6" /><path d="M9.5 13.5L12 11l2.5 2.5" />
      </svg>
      <p style={{ fontWeight: 500 }}>{title}</p>
      <p className="small muted" style={{ maxWidth: 360 }}>
        Drop the file here or choose it. We compare its fingerprint with the signed record.
      </p>
      <input
        ref={inputRef}
        id="pdf-input"
        type="file"
        accept="application/pdf,.pdf"
        className="sr-only"
        onChange={(e) => {
          const f = e.target.files?.[0]
          if (f) onFile(f)
          e.target.value = ''
        }}
      />
      <button className="btn btn-primary" style={{ marginTop: 4 }} disabled={busy} onClick={() => inputRef.current?.click()}>
        Choose PDF
      </button>
      <p className="tiny muted">Your file never leaves your device</p>
    </div>
  )
}

function NameCheck({ certId }: { certId: string }) {
  const [name, setName] = useState('')
  const [state, setState] = useState<'idle' | 'busy' | 'yes' | 'no'>('idle')
  const [err, setErr] = useState<string | null>(null)

  async function submit(e: FormEvent) {
    e.preventDefault()
    if (name.trim().length < 2) {
      setErr('Type the full name as it appears on the certificate.')
      return
    }
    setErr(null)
    setState('busy')
    try {
      const r = await api.nameCheck(certId, name)
      setState(r.match ? 'yes' : 'no')
    } catch (e2) {
      setErr(errorMessage(e2))
      setState('idle')
    }
  }

  return (
    <form className="card stack" style={{ gap: 10 }} onSubmit={submit}>
      <label htmlFor="namecheck" style={{ fontWeight: 500, fontSize: 14 }}>Type the name on the certificate</label>
      <div className="row" style={{ flexWrap: 'nowrap' }}>
        <input
          id="namecheck"
          className="input grow"
          value={name}
          autoComplete="off"
          placeholder="Full name"
          onChange={(e) => {
            setName(e.target.value)
            setState('idle')
            setErr(null)
          }}
        />
        <button className="btn btn-primary" disabled={state === 'busy'}>{state === 'busy' ? 'Checking…' : 'Check'}</button>
      </div>
      {state === 'yes' && <p className="small" style={{ color: '#166534', fontWeight: 500 }}>Name matches this certificate</p>}
      {state === 'no' && <p className="small" style={{ color: '#991B1B', fontWeight: 500 }}>Name does not match</p>}
      {err && <p className="field-error">{err}</p>}
      <p className="tiny muted">We only answer yes or no. The full name is never shown.</p>
    </form>
  )
}

function ManualId({ current }: { current: string | null }) {
  const [value, setValue] = useState('')
  const [err, setErr] = useState<string | null>(null)
  const navigate = useNavigate()

  function submit(e: FormEvent) {
    e.preventDefault()
    const id = cleanCertId(value)
    if (!CERT_ID_RE.test(id)) {
      setErr('IDs look like RP-7KQ2MX9A (RP- then 8 letters or digits).')
      return
    }
    setErr(null)
    setValue('')
    if (id !== current) navigate(`/verify/${id}`)
  }

  return (
    <form className="stack" style={{ gap: 6 }} onSubmit={submit}>
      <label htmlFor="manualid" className="small muted">No QR code? Enter a certificate ID</label>
      <div className="row" style={{ flexWrap: 'nowrap' }}>
        <input
          id="manualid"
          className="input mono grow"
          placeholder="RP-XXXXXXXX"
          value={value}
          autoCapitalize="characters"
          onChange={(e) => {
            setValue(e.target.value)
            setErr(null)
          }}
        />
        <button className="btn">Look up</button>
      </div>
      {err && <p className="field-error">{err}</p>}
    </form>
  )
}
