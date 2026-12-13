import { useEffect, useState, type FormEvent } from 'react'
import { useLocation, useNavigate, useSearchParams } from 'react-router-dom'
import { TopBar } from '../components'
import { getMe, login, setNewPassword } from '../lib/auth'
import { errorMessage } from '../lib/format'

// Issuers are invite-only (open sign-up would let anyone issue "genuine" certificates
// under any organisation's name). New organisers ask the team, who create the account
// with scripts/create-issuer.ps1.
const ACCESS_REQUEST_URL =
  'https://github.com/ElixR19/aws-codequest-2026/issues/new?title=' +
  encodeURIComponent('Issuer access request') +
  '&body=' +
  encodeURIComponent('Organisation name:\nOrganisation website:\n\n(Do not post email addresses here. We will reply on this issue.)\n')

export default function Login() {
  const navigate = useNavigate()
  const location = useLocation()
  const [params] = useSearchParams()
  const from = (location.state as { from?: string } | null)?.from ?? '/dashboard'

  const [step, setStep] = useState<'login' | 'newPassword'>('login')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [newPw, setNewPw] = useState('')
  const [newPw2, setNewPw2] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    getMe().then((me) => {
      if (me) navigate(from, { replace: true })
    })
  }, [navigate, from])

  async function submitLogin(e: FormEvent) {
    e.preventDefault()
    if (!email.trim() || !password) {
      setError('Enter your email and password.')
      return
    }
    setBusy(true)
    setError(null)
    try {
      const outcome = await login(email, password)
      if (outcome === 'NEW_PASSWORD') setStep('newPassword')
      else navigate(from, { replace: true })
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  async function submitNewPassword(e: FormEvent) {
    e.preventDefault()
    if (newPw.length < 8) {
      setError('Use at least 8 characters.')
      return
    }
    if (newPw !== newPw2) {
      setError("The two passwords don't match.")
      return
    }
    setBusy(true)
    setError(null)
    try {
      await setNewPassword(newPw)
      navigate(from, { replace: true })
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <TopBar />
      <main className="narrow" style={{ maxWidth: 440, paddingTop: 48 }}>
        <div className="card stack" style={{ padding: 26, gap: 18 }}>
          <div className="stack" style={{ gap: 6 }}>
            <h1 style={{ fontSize: 26 }}>{step === 'login' ? 'Issuer sign in' : 'Set a new password'}</h1>
            <p className="small muted">
              {step === 'login'
                ? 'For organisers who issue certificates. Accounts are created by the Real Paper admin.'
                : 'This is your first sign-in. Choose a password only you know.'}
            </p>
          </div>

          {params.get('expired') && step === 'login' && (
            <div className="alert alert-info">Your session expired. Sign in again.</div>
          )}
          {error && <div className="alert alert-error" role="alert">{error}</div>}

          {step === 'login' ? (
            <form className="stack" onSubmit={submitLogin}>
              <label className="field">
                Email
                <input className="input" type="email" autoComplete="username" value={email}
                  onChange={(e) => setEmail(e.target.value)} placeholder="organiser@example.com" />
              </label>
              <label className="field">
                Password
                <input className="input" type="password" autoComplete="current-password" value={password}
                  onChange={(e) => setPassword(e.target.value)} />
              </label>
              <button className="btn btn-primary btn-block" disabled={busy}>{busy ? 'Signing in…' : 'Sign in'}</button>
            </form>
          ) : (
            <form className="stack" onSubmit={submitNewPassword}>
              <label className="field">
                New password
                <input className="input" type="password" autoComplete="new-password" value={newPw}
                  onChange={(e) => setNewPw(e.target.value)} />
                <span className="hint">At least 8 characters with upper and lower case letters, a number and a symbol.</span>
              </label>
              <label className="field">
                Repeat new password
                <input className="input" type="password" autoComplete="new-password" value={newPw2}
                  onChange={(e) => setNewPw2(e.target.value)} />
              </label>
              <button className="btn btn-primary btn-block" disabled={busy}>{busy ? 'Saving…' : 'Save and continue'}</button>
            </form>
          )}
        </div>

        {step === 'login' && (
          <div className="card stack" style={{ padding: '18px 22px', gap: 6, marginTop: 12 }}>
            <p style={{ fontWeight: 600 }}>New organiser?</p>
            <p className="small muted">
              There is no open sign-up. Issuer accounts are approved by the Real Paper admin, so nobody
              can issue certificates in your organisation's name.
            </p>
            <a
              className="btn btn-sm"
              style={{ alignSelf: 'flex-start', marginTop: 6 }}
              href={ACCESS_REQUEST_URL}
              target="_blank"
              rel="noopener noreferrer"
            >
              Request issuer access
            </a>
          </div>
        )}
      </main>
    </>
  )
}
