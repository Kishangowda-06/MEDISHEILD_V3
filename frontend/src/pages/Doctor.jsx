import { useState } from 'react'
import { Link, Route, Routes } from 'react-router-dom'
import { api } from '../api.js'
import { useAuth } from '../auth.jsx'
import { ActivityChart, Timeline } from '../charts.jsx'
import { openCompanion } from '../Companion.jsx'
import Shell, { NotificationsPage, PendingGate } from '../Shell.jsx'
import { Banner, DAYS, Empty, Field, Loading, PageTitle, Panel, Stat, Status, Tabs, firstName, fmt, fmtDate, todayStr, useAction, useLoad } from '../ui.jsx'
import { DocActions, ProfilePage } from './Common.jsx'

const NAV = [
  { to: '/doctor', label: 'Dashboard', icon: '▦' }, { to: '/doctor/appointments', label: 'My Appointments', icon: '▣', badge: 'appointments' },
  { to: '/doctor/shared', label: 'Patient Records', icon: '▤' }, { to: '/doctor/request', label: 'Request Access', icon: '⬡' },
  { to: '/doctor/availability', label: 'Availability & Schedule', icon: '◷' }, { label: 'AI Assistant', icon: '✧', action: openCompanion }, { to: '/doctor/notifications', label: 'Notifications', icon: '♧', badge: 'total' },
  { to: '/doctor/profile', label: 'My Profile', icon: '♙' },
]

export default function DoctorApp() {
  const { user } = useAuth()
  if (user.status !== 'active') return <Shell role="doctor" nav={[]} title="Verification"><PendingGate user={user} /></Shell>
  return (
    <Shell role="doctor" nav={NAV}>
      <Routes>
        <Route index element={<Dashboard />} />
        <Route path="appointments" element={<Appointments />} />
        <Route path="availability" element={<Availability />} />
        <Route path="request" element={<RequestRecords />} />
        <Route path="shared" element={<Shared />} />
        <Route path="notifications" element={<NotificationsPage />} />
        <Route path="profile" element={<ProfilePage />} />
      </Routes>
    </Shell>
  )
}

function Dashboard() {
  const { user } = useAuth()
  const a = useLoad(() => api('/appointments'))
  const s = useLoad(() => api('/shared'))
  const [run] = useAction()
  const today = todayStr()
  const all = a.data || []
  const open = all.filter((x) => ['booked', 'confirmed'].includes(x.status) && x.date >= today).reverse()
  const act = (x, status) => run(async () => { await api(`/appointments/${x.id}/status`, { method: 'POST', body: { status } }); a.reload() }, `Marked ${status}.`)
  const wins = (user.availability && user.availability.windows) || []
  return (
    <>
      <Banner title={`Welcome, Dr. ${firstName(user.name)}`} sub={`${user.specialty}${user.hospital ? ' · ' + user.hospital : ''}`} />
      <section className="stats-grid">
        <Stat icon="▣" color="blue" label="Today's Appointments" value={a.data ? all.filter((x) => x.date === today && ['booked', 'confirmed'].includes(x.status)).length : '–'} />
        <Stat icon="▤" color="green" label="Patients Sharing Records" value={s.data ? s.data.length : '–'} />
        <Stat icon="✓" color="orange" label="Completed Consultations" value={a.data ? all.filter((x) => x.status === 'completed').length : '–'} />
        <Stat icon="♧" color="purple" label="Pending Requests" value={a.data ? all.filter((x) => x.status === 'booked').length : '–'} />
      </section>
      <section className="dashboard-grid">
        <Panel eyebrow="WORKSPACE ACTIVITY" title="Appointment Schedule" className="main-panel" action={<Link className="outline-btn" to="/doctor/appointments">View all ↗</Link>}>
          <Loading loading={a.loading} error={a.error}>
            {open.length === 0 ? <Empty>No open appointments.</Empty> : (
              <div className="table-wrap"><table><thead><tr><th>Patient</th><th>Reason</th><th>Date / Time</th><th>Status</th><th>Action</th></tr></thead><tbody>
                {open.slice(0, 8).map((x) => <tr key={x.id}><td>{x.patient.name}</td><td>{x.reason || '–'}</td><td>{fmtDate(x.date)} · {x.time}</td><td><Status s={x.status} /></td>
                  <td>{x.status === 'booked' ? <><button className="text-action" onClick={() => act(x, 'confirmed')}>Confirm</button> · <button className="text-action danger" onClick={() => act(x, 'declined')}>Decline</button></> : <button className="text-action" onClick={() => act(x, 'completed')}>Mark completed</button>}</td></tr>)}
              </tbody></table></div>
            )}
          </Loading>
        </Panel>
        <Panel eyebrow="BOOKINGS" title="Availability Status" className="side-panel">
          {wins.length === 0 ? <div className="alert warn small">You have not published availability, so patients cannot book you.</div> : (
            <div className="stack">{wins.map((w, i) => <div key={i} className="row between" style={{ fontSize: 13, borderBottom: '1px solid #edf1f6', paddingBottom: 8 }}><b>{DAYS[w.day]}</b><span className="muted">{w.start} – {w.end}</span></div>)}
              <div className="small muted">{user.availability.slot_minutes}-minute appointments</div></div>
          )}
          <div className="quick-actions"><h3>Quick Actions</h3>
            <Link className="quick-action" to="/doctor/availability"><span>＋</span>Edit availability<b>→</b></Link>
            <Link className="quick-action" to="/doctor/request"><span>＋</span>Request patient records<b>→</b></Link>
            <Link className="quick-action" to="/doctor/shared"><span>＋</span>Open shared records<b>→</b></Link>
          </div>
        </Panel>
      </section>
      <section className="bottom-grid">
        <Panel eyebrow="INSIGHTS" title="Appointments – next 7 days"><ActivityChart mode="next" events={open.map((x) => x.date)} label="appointments" /></Panel>
        <Panel eyebrow="LATEST UPDATES" title="Recent activity" className="activity-panel">
          <Timeline items={[...all].sort((x, y) => (y.created_at || '').localeCompare(x.created_at || '')).slice(0, 4).map((x) => ({ title: `${x.patient.name} · ${x.status}`, sub: `${fmtDate(x.date)} ${x.time} · booked ${fmt(x.created_at)}` }))} empty="No bookings yet." />
        </Panel>
      </section>
    </>
  )
}

function Appointments() {
  const { data, error, loading, reload } = useLoad(() => api('/appointments'))
  const [run] = useAction()
  const [tab, setTab] = useState('open')
  const act = (a, status) => run(async () => { await api(`/appointments/${a.id}/status`, { method: 'POST', body: { status } }); reload() }, `Marked ${status}.`)
  const cancel = (a) => confirm('Cancel this appointment?') && run(async () => { await api(`/appointments/${a.id}/cancel`, { method: 'POST' }); reload() }, 'Cancelled.')
  const open = (data || []).filter((a) => ['booked', 'confirmed'].includes(a.status)).reverse()
  const rows = tab === 'open' ? open : (data || []).filter((a) => !['booked', 'confirmed'].includes(a.status))
  return (
    <>
      <PageTitle eyebrow="SCHEDULE" title="My Appointments" />
      <Tabs tabs={[['open', `Open (${open.length})`], ['past', 'Completed & cancelled']]} value={tab} onChange={setTab} />
      <Loading loading={loading} error={error}>{rows.length === 0 ? <Empty>Nothing here.</Empty> : <div className="stack">{rows.map((a) => (
        <div className="item" key={a.id}>
          <div className="row between"><h4>{fmtDate(a.date)} · {a.time}</h4><Status s={a.status} /></div>
          <div className="meta"><span>{a.patient.name} <span className="mono">({a.patient.id})</span></span>{a.reason && <span>“{a.reason}”</span>}</div>
          {['booked', 'confirmed'].includes(a.status) && <div className="row">
            {a.status === 'booked' && <button className="btn btn-primary btn-sm" onClick={() => act(a, 'confirmed')}>Confirm</button>}
            {a.status === 'booked' && <button className="btn btn-danger-outline btn-sm" onClick={() => act(a, 'declined')}>Decline</button>}
            {a.status === 'confirmed' && <button className="btn btn-primary btn-sm" onClick={() => act(a, 'completed')}>Mark completed</button>}
            <button className="btn btn-danger-outline btn-sm" onClick={() => cancel(a)}>Cancel</button></div>}
        </div>))}</div>}</Loading>
    </>
  )
}

function Availability() {
  const { user, refresh } = useAuth()
  const av = user.availability || {}
  const [step, setStep] = useState(av.slot_minutes || 20)
  const [wins, setWins] = useState(av.windows && av.windows.length ? av.windows : [{ day: 0, start: '09:00', end: '13:00' }])
  const [run, busy] = useAction()
  const upd = (i, k, v) => setWins(wins.map((w, j) => (j === i ? { ...w, [k]: k === 'day' ? Number(v) : v } : w)))
  const save = () => run(async () => { await api('/me/availability', { method: 'PUT', body: { slot_minutes: Number(step), windows: wins } }); await refresh() }, 'Availability saved. Patients can now book these slots.')
  return (
    <>
      <PageTitle eyebrow="SCHEDULE" title="Availability & Schedule" sub="Weekly time windows in which patients can book you. Windows on the same day must not overlap." />
      <Panel>
        <div className="stack">
          <Field label="Appointment length"><select value={step} onChange={(e) => setStep(e.target.value)} style={{ maxWidth: 200 }}>{[10, 15, 20, 30, 45, 60].map((m) => <option key={m} value={m}>{m} minutes</option>)}</select></Field>
          {wins.map((w, i) => (
            <div className="row" key={i}>
              <select style={{ width: 150 }} value={w.day} onChange={(e) => upd(i, 'day', e.target.value)} aria-label="Day">{DAYS.map((d, k) => <option key={d} value={k}>{d}</option>)}</select>
              <input type="time" style={{ width: 130 }} value={w.start} onChange={(e) => upd(i, 'start', e.target.value)} aria-label="Start" />
              <span>to</span>
              <input type="time" style={{ width: 130 }} value={w.end} onChange={(e) => upd(i, 'end', e.target.value)} aria-label="End" />
              <button className="btn btn-danger-outline btn-sm" onClick={() => setWins(wins.filter((_, j) => j !== i))}>Remove</button>
            </div>
          ))}
          <div className="row"><button className="btn btn-outline" onClick={() => setWins([...wins, { day: 0, start: '09:00', end: '13:00' }])}>+ Add window</button><button className="btn btn-primary" disabled={busy} onClick={save}>Save availability</button></div>
        </div>
      </Panel>
    </>
  )
}

const CATS = ['Lab report', 'Prescription', 'Imaging / Scan', 'Discharge summary', 'Medical history', 'Vaccination', 'Insurance', 'Other']
function RequestRecords() {
  const mine = useLoad(() => api('/consents/mine'))
  const [f, setF] = useState({ patient_id: '', patient_name: '', purpose: '', duration_hours: 24, categories: [] })
  const [run, busy] = useAction()
  const toggle = (c) => setF({ ...f, categories: f.categories.includes(c) ? f.categories.filter((x) => x !== c) : [...f.categories, c] })
  const submit = async (e) => {
    e.preventDefault()
    const r = await run(() => api('/consents/access', { method: 'POST', body: { ...f, duration_hours: Number(f.duration_hours) } }), 'Request sent. The patient will be asked to approve.')
    if (r) { setF({ ...f, patient_id: '', patient_name: '', purpose: '' }); mine.reload() }
  }
  const withdraw = (c) => run(async () => { await api(`/consents/${c.id}/withdraw`, { method: 'POST' }); mine.reload() }, 'Withdrawn.')
  const rows = (mine.data || []).filter((c) => c.kind === 'access')
  return (
    <>
      <PageTitle eyebrow="CONSENT" title="Request Patient Records" sub="You can only see what the patient chooses to share, for the time they allow." />
      <Panel eyebrow="NEW REQUEST" title="Ask a patient for access">
        <form className="form" onSubmit={submit}>
          <div className="two">
            <Field label="Patient MedShield ID" hint="Ask the patient for it (looks like MS-P-XXXXXXXX)"><input value={f.patient_id} onChange={(e) => setF({ ...f, patient_id: e.target.value })} required placeholder="MS-P-…" /></Field>
            <Field label="Patient full name" hint="Must match the ID"><input value={f.patient_name} onChange={(e) => setF({ ...f, patient_name: e.target.value })} required /></Field>
          </div>
          <div><div className="small" style={{ fontWeight: 700, color: '#35506c', marginBottom: 7 }}>Kinds of records needed (optional)</div><div className="chips">{CATS.map((c) => <button type="button" key={c} className={`chip ${f.categories.includes(c) ? 'on' : ''}`} onClick={() => toggle(c)}>{c}</button>)}</div></div>
          <Field label="Purpose"><input value={f.purpose} onChange={(e) => setF({ ...f, purpose: e.target.value })} required minLength={5} maxLength={300} placeholder="e.g. Review previous blood tests before consultation" /></Field>
          <Field label="Access needed for (hours)"><input type="number" min="1" max="720" value={f.duration_hours} onChange={(e) => setF({ ...f, duration_hours: e.target.value })} style={{ maxWidth: 160 }} /></Field>
          <div><button className="btn btn-primary" disabled={busy}>Send request</button></div>
        </form>
      </Panel>
      <Panel eyebrow="TRACKING" title="My requests">
        <Loading loading={mine.loading} error={mine.error}>{rows.length === 0 ? <Empty>No requests yet.</Empty> : <div className="stack">{rows.map((c) => (
          <div className="item" key={c.id}><div className="row between"><h4>{c.patient.name} <span className="mono muted">{c.patient.id}</span></h4><Status s={c.status} /></div>
            <div className="meta"><span>{c.purpose}</span><span>Sent {fmt(c.created_at)}</span>{c.expires_at && <span>Until {fmt(c.expires_at)}</span>}</div>
            {c.status === 'pending' && <div><button className="btn btn-danger-outline btn-sm" onClick={() => withdraw(c)}>Withdraw</button></div>}
            {c.status === 'approved' && <div><Link className="btn btn-primary btn-sm" to="/doctor/shared">Open shared records</Link></div>}</div>))}</div>}</Loading>
      </Panel>
    </>
  )
}

function Shared() {
  const { data, error, loading } = useLoad(() => api('/shared'))
  return (
    <>
      <PageTitle eyebrow="CONSENT-BASED ACCESS" title="Patient Records" sub="Records patients have approved for you. Access ends automatically when the time is up or the patient revokes it. Every opening is logged." />
      <Loading loading={loading} error={error}>{data && data.length === 0 ? <Empty>No active shares. Send a request from “Request Access”.</Empty> : <div className="stack">{(data || []).map((c) => (
        <Panel key={c.id} eyebrow={c.patient.id} title={c.patient.name} action={<span className="status warning">until {fmt(c.expires_at)}</span>}>
          <div className="small muted" style={{ marginBottom: 10 }}>Purpose: {c.purpose}</div>
          <div className="stack">{c.documents.map((d) => <div className="item" key={d.id}><h4>{d.title}</h4><div className="meta"><span>{d.category}</span></div><DocActions doc={{ ...d, filename: d.title }} /></div>)}</div>
        </Panel>))}</div>}</Loading>
    </>
  )
}
