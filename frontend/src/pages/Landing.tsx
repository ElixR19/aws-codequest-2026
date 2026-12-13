import { useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { ArrowIcon, TopBar } from '../components'
import { CERT_ID_RE, cleanCertId } from '../lib/hash'
import { ProofLens } from '../lens'
import { Tile, type Glyph, type TileColor } from '../tiles'

const STEPS = [
  { n: '01', title: 'Organiser signs it', text: 'With a secure AWS key' },
  { n: '02', title: 'Anyone checks it', text: 'Scan the QR or upload the PDF' },
  { n: '03', title: 'Stays private', text: 'Only initials are shown' },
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
      <TopBar right={<Link className="btn btn-sm" to="/login">Organiser login</Link>} />
      <main className="container stack" style={{ gap: 64 }}>
        <section className="hero">
          <div className="hero-copy">
            <h1>
              Real{' '}
              <br />
              Paper
            </h1>
            <p className="byline">Is this certificate real?</p>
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
              <button className="btn btn-primary">
                Verify
                <span className="arrow-dot"><ArrowIcon /></span>
              </button>
            </form>
            {err && <p className="field-error">{err}</p>}
            <p className="tiny muted">Your file stays on your device.</p>
          </div>
          <div className="hero-side">
            <ProofLens />
          </div>
        </section>

        <section className="verdicts" aria-label="Possible results">
          <Verdict n={1} color="green" glyph="check" title="Real" />
          <Verdict n={2} color="orange" glyph="split" title="Edited" />
          <Verdict n={3} color="pink" glyph="slash" title="Cancelled" />
          <Verdict n={4} color="purple" glyph="ring" title="Not found" />
        </section>

        <section className="rows" aria-label="How it works">
          {STEPS.map((s) => (
            <div className="svc-row" key={s.n}>
              <span className="svc-n">{s.n}</span>
              <h3>{s.title}</h3>
              <p>{s.text}</p>
              <span className="arrow-dot"><ArrowIcon /></span>
            </div>
          ))}
        </section>

        <footer className="footer-line">
          <span>Real Paper · AWS CodeQuest 2026</span>
        </footer>
      </main>
    </>
  )
}

function Verdict({ n, color, glyph, title }: { n: number; color: TileColor; glyph: Glyph; title: string }) {
  return (
    <div className="verdict" data-n={n}>
      <Tile color={color} glyph={glyph} size={44} />
      <p className="verdict-title">{title}</p>
    </div>
  )
}
