import { useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { ArrowIcon, TopBar } from '../components'
import { CERT_ID_RE, cleanCertId } from '../lib/hash'
import { ProofLens } from '../lens'
import { Tile, type Glyph, type TileColor } from '../tiles'

const STEPS = [
  {
    n: '01',
    title: 'Issuer signs',
    text: 'A trusted organiser uploads a CSV. Each certificate gets an ID, a QR code and a signature from a key in AWS KMS that never leaves AWS.',
  },
  {
    n: '02',
    title: 'Anyone checks',
    text: "A recruiter scans the QR. The PDF's fingerprint is computed in the browser and compared with the signed record.",
  },
  {
    n: '03',
    title: "Only what's needed",
    text: "The check shows the event, date, issuer and the holder's initials. Never an email address or full name.",
  },
]

const NUMBERS = [
  { value: '1 s', label: 'To check a certificate' },
  { value: 'P-256', label: 'ECDSA key held in AWS KMS' },
  { value: '0', label: 'Emails or full names shown' },
  { value: '4', label: 'Possible answers' },
]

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
      <TopBar right={<Link className="btn btn-sm" to="/login">Issuer sign in</Link>} />
      <main className="container stack" style={{ gap: 56 }}>
        <section className="hero">
          <span className="hero-ghost" aria-hidden="true">REAL PAPER</span>
          <div className="hero-copy">
            <p className="pill-note">Certificates signed with AWS KMS</p>
            <h1>
              Is this certificate real? <span className="dim">Know in one second.</span>
            </h1>
            <p className="lead">
              Scan the QR code or drop the PDF. Real Paper checks it against a record the issuer signed, and tells you if
              it was changed or withdrawn.
            </p>
            <form className="hero-form" onSubmit={submit}>
              <label htmlFor="hero-id" className="sr-only">Certificate ID</label>
              <input
                id="hero-id"
                className="input mono"
                placeholder="RP-7KQ2MX9A"
                value={id}
                onChange={(e) => {
                  setId(e.target.value)
                  setErr(null)
                }}
              />
              <button className="btn btn-primary btn-arrowed">
                Verify a certificate
                <span className="arrow-dot light"><ArrowIcon /></span>
              </button>
            </form>
            {err && <p className="field-error">{err}</p>}
            <p className="small muted">No sign-up. Your PDF is checked on your device and never uploaded.</p>
          </div>

          <div className="hero-side">
            <ProofLens />
            <p className="lens-hint">Move over the certificate to see the proof under it.</p>
          </div>
        </section>

        <section aria-label="What the check can say">
          <div className="section-head">
            <p className="eyebrow">Four possible answers</p>
          </div>
          <div className="verdicts">
            <Verdict color="green" glyph="check" title="Genuine" text="Matches the signed record" />
            <Verdict color="orange" glyph="split" title="Modified" text="The file was changed" />
            <Verdict color="pink" glyph="slash" title="Revoked" text="Withdrawn by the issuer" />
            <Verdict color="purple" glyph="ring" title="Not found" text="Never issued" />
          </div>
        </section>

        <section aria-label="How it works">
          <div className="section-head">
            <p className="eyebrow">How it works</p>
            <h2>Signed once. Checked by anyone.</h2>
          </div>
          <div className="rows">
            {STEPS.map((s) => (
              <div className="svc-row" key={s.n}>
                <span className="svc-n">{s.n}</span>
                <h3>{s.title}</h3>
                <p>{s.text}</p>
                <span className="arrow-dot"><ArrowIcon /></span>
              </div>
            ))}
          </div>
        </section>

        <section className="numbers" aria-label="By the numbers">
          <p className="eyebrow">By the numbers</p>
          <h2>Proof in the record, not the paper.</h2>
          <div className="numbers-grid">
            {NUMBERS.map((n) => (
              <div key={n.label}>
                <strong>{n.value}</strong>
                <span>{n.label}</span>
              </div>
            ))}
          </div>
        </section>

        <footer className="footer-line">
          <span>Real Paper · AWS CodeQuest 2026</span>
          <span>Lambda · API Gateway · DynamoDB · KMS · S3 · Cognito · SES · Amplify</span>
        </footer>
      </main>
    </>
  )
}

function Verdict({ color, glyph, title, text }: { color: TileColor; glyph: Glyph; title: string; text: string }) {
  return (
    <div className="verdict">
      <Tile color={color} glyph={glyph} size={46} />
      <div>
        <p className="verdict-title">{title}</p>
        <p className="small muted">{text}</p>
      </div>
    </div>
  )
}
