import { useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { TopBar } from '../components'
import { CERT_ID_RE, cleanCertId } from '../lib/hash'

export default function Landing() {
  const [id, setId] = useState('')
  const [err, setErr] = useState<string | null>(null)
  const navigate = useNavigate()

  function submit(e: FormEvent) {
    e.preventDefault()
    const clean = cleanCertId(id)
    if (!clean) {
      navigate('/verify')
      return
    }
    if (!CERT_ID_RE.test(clean)) {
      setErr('IDs look like RP-7KQ2MX9A.')
      return
    }
    navigate(`/verify/${clean}`)
  }

  return (
    <>
      <TopBar right={<Link className="btn" to="/login">Issuer sign in</Link>} />
      <main className="container">
        <section className="hero">
          <div className="hero-copy">
            <p className="pill-note">Certificates signed with AWS KMS</p>
            <h1>Is this certificate real? Know in one second.</h1>
            <p className="lead">
              Scan the QR code or drop the PDF. Real Paper checks it against a record the issuer signed, and tells you if
              it was changed or withdrawn.
            </p>
            <form className="row" style={{ maxWidth: 540 }} onSubmit={submit}>
              <label htmlFor="hero-id" className="sr-only">Certificate ID</label>
              <input
                id="hero-id"
                className="input mono grow"
                style={{ minHeight: 52, flexBasis: 220 }}
                placeholder="RP-7KQ2MX9A"
                value={id}
                onChange={(e) => {
                  setId(e.target.value)
                  setErr(null)
                }}
              />
              <button className="btn btn-primary" style={{ minHeight: 52, padding: '0 24px' }}>Verify a certificate</button>
            </form>
            {err && <p className="field-error">{err}</p>}
            <p className="small muted">No sign-up. Your PDF is checked on your device and never uploaded.</p>
          </div>

          <div className="hero-side">
            <div className="card stack" style={{ width: '100%', maxWidth: 380, borderRadius: 18, padding: 22, gap: 14 }} aria-hidden="true">
              <div className="row between">
                <span className="small muted">Certificate</span>
                <span className="mono small">RP-7KQ2MX9A</span>
              </div>
              <div className="status status-GENUINE" style={{ flexDirection: 'row', textAlign: 'left', padding: 18, gap: 14 }}>
                <svg width="36" height="36" viewBox="0 0 24 24" fill="none" stroke="#15803D" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
                  <circle cx="12" cy="12" r="9" /><path d="M8 12l3 3 5-6" />
                </svg>
                <div>
                  <p className="status-title" style={{ fontSize: 24 }}>Genuine</p>
                  <p className="small">Unchanged since issue</p>
                </div>
              </div>
              <div className="stack small" style={{ gap: 8 }}>
                <div className="row between"><span className="muted">Event</span><b style={{ fontWeight: 500 }}>HackFest 2026</b></div>
                <div className="row between"><span className="muted">Issuer</span><b style={{ fontWeight: 500 }}>KIIT Coding Club</b></div>
                <div className="row between"><span className="muted">Holder</span><b style={{ fontWeight: 500 }}>A. R.</b></div>
              </div>
            </div>
          </div>
        </section>

        <section className="grid" aria-label="How it works">
          <div className="card stack step-card" style={{ gap: 10, padding: 22 }}>
            <h2>1. Issuer signs</h2>
            <p className="small muted">
              A trusted organiser uploads a CSV. Each certificate gets an ID, a QR code and a signature from a key in AWS
              KMS that never leaves AWS.
            </p>
          </div>
          <div className="card stack step-card" style={{ gap: 10, padding: 22 }}>
            <h2>2. Anyone checks</h2>
            <p className="small muted">
              A recruiter scans the QR. The PDF's fingerprint is computed in the browser and compared with the signed
              record.
            </p>
          </div>
          <div className="card stack step-card" style={{ gap: 10, padding: 22 }}>
            <h2>3. Only what's needed</h2>
            <p className="small muted">
              The check shows the event, date, issuer and the holder's initials. Never an email address or full name.
            </p>
          </div>
        </section>
      </main>
    </>
  )
}
