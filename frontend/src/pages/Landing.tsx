import { useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { TopBar } from '../components'
import { CERT_ID_RE, cleanCertId } from '../lib/hash'
import { Tile, TileMosaic, type Glyph, type TileColor } from '../tiles'

const STEPS: { n: string; title: string; text: string; color: TileColor; glyph: Glyph }[] = [
  {
    n: '01',
    title: 'Issuer signs',
    text: 'A trusted organiser uploads a CSV. Each certificate gets an ID, a QR code and a signature from a key in AWS KMS that never leaves AWS.',
    color: 'orange',
    glyph: 'key',
  },
  {
    n: '02',
    title: 'Anyone checks',
    text: "A recruiter scans the QR. The PDF's fingerprint is computed in the browser and compared with the signed record.",
    color: 'blue',
    glyph: 'qr',
  },
  {
    n: '03',
    title: "Only what's needed",
    text: "The check shows the event, date, issuer and the holder's initials. Never an email address or full name.",
    color: 'pink',
    glyph: 'seal',
  },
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
      <main className="container">
        <section className="hero">
          <div className="hero-copy">
            <p className="pill-note">Certificates signed with AWS KMS</p>
            <h1>
              Is this certificate real? <span className="dim">Know in one second.</span>
            </h1>
            <p className="lead">
              Scan the QR code or drop the PDF. Real Paper checks it against a record the issuer signed, and tells you if
              it was changed or withdrawn.
            </p>
            <form className="row" style={{ maxWidth: 560, gap: 0 }} onSubmit={submit}>
              <label htmlFor="hero-id" className="sr-only">Certificate ID</label>
              <input
                id="hero-id"
                className="input mono grow"
                style={{ minHeight: 56, flexBasis: 220, fontSize: 16 }}
                placeholder="RP-7KQ2MX9A"
                value={id}
                onChange={(e) => {
                  setId(e.target.value)
                  setErr(null)
                }}
              />
              <button className="btn btn-primary" style={{ minHeight: 56, padding: '0 26px' }}>Verify a certificate</button>
            </form>
            {err && <p className="field-error">{err}</p>}
            <p className="small muted">No sign-up. Your PDF is checked on your device and never uploaded.</p>
          </div>

          <div className="hero-side">
            <TileMosaic />
          </div>
        </section>

        <section className="stack" style={{ gap: 0 }} aria-label="What the check can say">
          <p className="eyebrow" style={{ marginBottom: 14 }}>Four possible answers</p>
          <div className="verdicts">
            <Verdict color="green" glyph="check" title="Genuine" text="Matches the signed record" />
            <Verdict color="orange" glyph="split" title="Modified" text="The file was changed" />
            <Verdict color="pink" glyph="slash" title="Revoked" text="Withdrawn by the issuer" />
            <Verdict color="purple" glyph="ring" title="Not found" text="Never issued" />
          </div>
        </section>

        <section className="steps" style={{ marginTop: 56 }} aria-label="How it works">
          {STEPS.map((s) => (
            <div className="step" key={s.n}>
              <div className="step-head">
                <span className="eyebrow">{s.n}</span>
                <Tile color={s.color} glyph={s.glyph} size={40} />
              </div>
              <h2>{s.title}</h2>
              <p>{s.text}</p>
            </div>
          ))}
        </section>

        <footer className="footer-line">
          <span className="eyebrow">Real Paper · AWS CodeQuest 2026</span>
          <span className="eyebrow">Lambda · API Gateway · DynamoDB · KMS · S3 · Cognito · SES · Amplify</span>
        </footer>
      </main>
    </>
  )
}

function Verdict({ color, glyph, title, text }: { color: TileColor; glyph: Glyph; title: string; text: string }) {
  return (
    <div className="verdict">
      <Tile color={color} glyph={glyph} size={44} />
      <div>
        <p className="verdict-title">{title}</p>
        <p className="small muted">{text}</p>
      </div>
    </div>
  )
}
