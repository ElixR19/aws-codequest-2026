import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { ErrorBox, RequireAuth, Spinner, TopBar } from '../components'
import { api } from '../lib/api'
import { logout, type Me } from '../lib/auth'
import { errorMessage, formatDate, todayIso } from '../lib/format'
import type { EventItem, NewEvent } from '../lib/types'

export function IssuerBar({ me }: { me: Me }) {
  const navigate = useNavigate()
  return (
    <TopBar
      right={
        <>
          <span className="small muted" style={{ maxWidth: 220, overflow: 'hidden', textOverflow: 'ellipsis' }}>{me.email}</span>
          <Link className="btn btn-sm btn-ghost" to="/verify">Verify page</Link>
          <button
            className="btn btn-sm"
            onClick={async () => {
              await logout()
              navigate('/login', { replace: true })
            }}
          >
            Sign out
          </button>
        </>
      }
    />
  )
}

export function NotIssuerNote({ me }: { me: Me }) {
  if (me.isIssuer) return null
  return (
    <div className="alert alert-error">
      Your account is signed in but isn't in the <b>issuers</b> group, so you can't create events or certificates. Ask the
      Real Paper admin to add you.
    </div>
  )
}

export default function Dashboard() {
  return <RequireAuth>{(me) => <DashboardInner me={me} />}</RequireAuth>
}

function DashboardInner({ me }: { me: Me }) {
  const [events, setEvents] = useState<EventItem[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [showForm, setShowForm] = useState(false)

  const load = useCallback(() => {
    setError(null)
    setEvents(null)
    api
      .listEvents()
      .then((r) => setEvents(r.events))
      .catch((e) => setError(errorMessage(e)))
  }, [])

  useEffect(load, [load])

  return (
    <>
      <IssuerBar me={me} />
      <main className="container stack" style={{ gap: 20 }}>
        <div className="row between">
          <div>
            <p className="small muted">Issuer dashboard</p>
            <h1 style={{ fontSize: 30 }}>Your events</h1>
          </div>
          {!showForm && (
            <button className="btn btn-primary" onClick={() => setShowForm(true)}>New event</button>
          )}
        </div>

        <NotIssuerNote me={me} />

        {showForm && (
          <NewEventForm
            onCancel={() => setShowForm(false)}
            onCreated={(ev) => {
              setShowForm(false)
              setEvents((list) => [ev, ...(list ?? [])])
            }}
          />
        )}

        {error && <ErrorBox message={error} onRetry={load} />}
        {!events && !error && <Spinner label="Loading your events…" />}

        {events && events.length === 0 && !showForm && (
          <div className="card empty">
            <h3>Create your first event</h3>
            <p>An event groups the certificates you issue, like a hackathon or a workshop.</p>
            <button className="btn btn-primary" onClick={() => setShowForm(true)}>New event</button>
          </div>
        )}

        {events && events.length > 0 && (
          <div className="grid">
            {events.map((ev) => (
              <Link
                key={ev.eventId}
                to={`/events/${ev.eventId}`}
                state={{ event: ev }}
                className="card stack"
                style={{ gap: 8, textDecoration: 'none', color: 'inherit' }}
              >
                <div className="row between">
                  <span className="mono tiny muted">{ev.eventId}</span>
                  <span className="badge badge-blue">{ev.certCount} {ev.certCount === 1 ? 'certificate' : 'certificates'}</span>
                </div>
                <h2 style={{ fontSize: 19 }}>{ev.name}</h2>
                <p className="small muted">{ev.issuerOrg} · {formatDate(ev.date)}</p>
                {ev.description && <p className="small" style={{ color: 'var(--ink-2)' }}>{ev.description}</p>}
              </Link>
            ))}
          </div>
        )}
      </main>
    </>
  )
}

function NewEventForm({ onCancel, onCreated }: { onCancel: () => void; onCreated: (ev: EventItem) => void }) {
  const [form, setForm] = useState<NewEvent>({ name: '', date: todayIso(), issuerOrg: '', description: '' })
  const [errors, setErrors] = useState<Partial<Record<keyof NewEvent, string>>>({})
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  function validate(f: NewEvent) {
    const e: Partial<Record<keyof NewEvent, string>> = {}
    const name = f.name.trim()
    const org = f.issuerOrg.trim()
    if (name.length < 3 || name.length > 80) e.name = 'Use 3 to 80 characters.'
    if (!/^\d{4}-\d{2}-\d{2}$/.test(f.date)) e.date = 'Pick a date.'
    if (org.length < 2 || org.length > 60) e.issuerOrg = 'Use 2 to 60 characters.'
    if (f.description.trim().length > 200) e.description = 'Keep it under 200 characters.'
    return e
  }

  async function submit(ev: FormEvent) {
    ev.preventDefault()
    const e = validate(form)
    setErrors(e)
    if (Object.keys(e).length) return
    setBusy(true)
    setError(null)
    try {
      const r = await api.createEvent({
        name: form.name.trim(),
        date: form.date,
        issuerOrg: form.issuerOrg.trim(),
        description: form.description.trim(),
      })
      onCreated(r.event)
    } catch (err) {
      setError(errorMessage(err))
    } finally {
      setBusy(false)
    }
  }

  const set = (k: keyof NewEvent) => (e: { target: { value: string } }) => {
    setForm((f) => ({ ...f, [k]: e.target.value }))
    setErrors((x) => ({ ...x, [k]: undefined }))
  }

  return (
    <form className="card stack" style={{ padding: 22 }} onSubmit={submit}>
      <h2 style={{ fontSize: 20 }}>New event</h2>
      {error && <div className="alert alert-error">{error}</div>}
      <div className="grid" style={{ gap: 14 }}>
        <label className="field">
          Event name
          <input className="input" value={form.name} onChange={set('name')} placeholder="HackFest 2026 Participation" />
          {errors.name && <span className="field-error">{errors.name}</span>}
        </label>
        <label className="field">
          Issuing organisation
          <input className="input" value={form.issuerOrg} onChange={set('issuerOrg')} placeholder="KIIT Coding Club" />
          {errors.issuerOrg && <span className="field-error">{errors.issuerOrg}</span>}
        </label>
        <label className="field">
          Event date
          <input className="input" type="date" value={form.date} onChange={set('date')} />
          {errors.date && <span className="field-error">{errors.date}</span>}
        </label>
      </div>
      <label className="field">
        Description <span className="hint">Printed on the certificate. Optional, up to 200 characters.</span>
        <textarea className="input" value={form.description} onChange={set('description')}
          placeholder="For participating in the 12-hour hackathon" maxLength={200} />
        {errors.description && <span className="field-error">{errors.description}</span>}
      </label>
      <div className="row" style={{ justifyContent: 'flex-end' }}>
        <button type="button" className="btn" onClick={onCancel}>Cancel</button>
        <button className="btn btn-primary" disabled={busy}>{busy ? 'Creating…' : 'Create event'}</button>
      </div>
    </form>
  )
}
