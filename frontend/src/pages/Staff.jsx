import { useState } from 'react'
import { Link, Route, Routes, useNavigate } from 'react-router-dom'
import { api } from '../api.js'
import { useAuth } from '../auth.jsx'
import { staffFlavor } from '../portals.js'
import { ActivityChart, Timeline } from '../charts.jsx'
import { openCompanion } from '../Companion.jsx'
import Shell, { NotificationsPage, PendingGate } from '../Shell.jsx'
import { Banner, Empty, Field, Loading, PageTitle, Panel, Stat, Status, fmt, useAction, useLoad } from '../ui.jsx'
import { ProfilePage } from './Common.jsx'

const CATS = ['Lab report', 'Prescription', 'Imaging / Scan', 'Discharge summary', 'Medical history', 'Vaccination', 'Insurance', 'Other']

export default function StaffApp() {
  const { user } = useAuth()
  const lab = staffFlavor(user) === 'laboratory'
  const nav = [
    { to: '/staff', label: 'Dashboard', icon: '▦' },
    { to: '/staff/submit', label: lab ? 'Upload Lab Reports' : 'Document Upload', icon: '⇪' },
    { to: '/staff/requests', label: lab ? 'Upload History & Requests' : 'Permission Requests', icon: '⬡', badge: 'requests' },
{ label: 'AI Assistant', icon: '✧', action: openCompanion },
    { to: '/staff/notifications', label: 'Notifications', icon: '♧', badge: 'total' },
    { to: '/staff/profile', label: 'My Profile', icon: '♙' },
  ]
  if (user.status !== 'active') return <Shell role="staff" nav={[]} title="Verification"><PendingGate user={user} /></Shell>
  return (
    <Shell role="staff" nav={nav}>
      <Routes>
        <Route index element={<Dashboard lab={lab} />} />
        <Route path="submit" element={<Submit lab={lab} />} />
        <Route path="requests" element={<Requests />} />
        <Route path="notifications" element={<NotificationsPage />} />
        <Route path="profile" element={<ProfilePage />} />
      </Routes>
    </Shell>
  )
}

function Dashboard({ lab }) {
  const { user } = useAuth()
  const { data, error, loading } = useLoad(() => api('/consents/mine'))
  const all = data || []
  const active = all.filter((c) => ['pending', 'approved'].includes(c.status))
  return (
    <>
      <Banner title={lab ? 'Welcome to the Laboratory Portal' : 'Welcome, Hospital Staff'} sub={`${user.name} · ${user.hospital || ''}`} symbol={lab ? '⚗' : '▣'} />
      <section className="stats-grid">
        <Stat icon="⬡" color="blue" label="Requests Sent" value={data ? all.length : '–'} />
        <Stat icon="♧" color="orange" label="Pending Patient Approval" value={data ? all.filter((c) => c.status === 'pending').length : '–'} />
        <Stat icon="✓" color="green" label="Approved – Awaiting Upload" value={data ? all.filter((c) => c.status === 'approved').length : '–'} />
        <Stat icon="⇪" color="purple" label="Reports Uploaded" value={data ? all.filter((c) => c.status === 'completed').length : '–'} />
      </section>
      <section className="dashboard-grid">
        <Panel eyebrow="WORKSPACE ACTIVITY" title="Pending Permission Requests" className="main-panel" action={<Link className="btn btn-primary btn-sm" to="/staff/submit">New request</Link>}>
          <Loading loading={loading} error={error}>
            {active.length === 0 ? <Empty>No open requests. Start one with “{lab ? 'Upload Lab Reports' : 'Document Upload'}”.</Empty> : (
              <div className="table-wrap"><table><thead><tr><th>Patient</th><th>Report</th><th>Sent</th><th>Status</th><th>Action</th></tr></thead><tbody>
                {active.slice(0, 8).map((c) => <tr key={c.id}><td>{c.patient.name}</td><td>{c.report_title}</td><td>{fmt(c.created_at)}</td><td><Status s={c.status} /></td><td><Link className="text-action" to="/staff/requests">{c.status === 'approved' ? 'Upload' : 'View'}</Link></td></tr>)}
              </tbody></table></div>
            )}
          </Loading>
        </Panel>
        <Panel eyebrow="HOW IT WORKS" title="Consent first" className="side-panel">
          <p className="side-description">You can add a report to a patient's vault only after the patient approves your request. Each approval allows one upload within its time window, and you can never read the vault back.</p>
          <div className="quick-actions"><h3>Quick Actions</h3>
            <Link className="quick-action" to="/staff/submit"><span>＋</span>Request permission to upload<b>→</b></Link>
            <Link className="quick-action" to="/staff/requests"><span>＋</span>Open my requests<b>→</b></Link>
          </div>
        </Panel>
      </section>
      <section className="bottom-grid">
        <Panel eyebrow="INSIGHTS" title="Requests sent"><ActivityChart events={all.map((c) => c.created_at)} label="requests" /></Panel>
        <Panel eyebrow="LATEST UPDATES" title="Recent activity" className="activity-panel">
          <Timeline items={all.slice(0, 4).map((c) => ({ title: `${c.report_title} · ${c.status}`, sub: `${c.patient.name} · ${fmt(c.created_at)}` }))} empty="No requests yet." />
        </Panel>
      </section>
    </>
  )
}

function Submit({ lab }) {
  const navigate = useNavigate()
  const [f, setF] = useState({ patient_id: '', patient_name: '', title: '', category: lab ? 'Lab report' : 'Discharge summary', purpose: '' })
  const [run, busy] = useAction()
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  const submit = async (e) => {
    e.preventDefault()
    const r = await run(() => api('/consents/upload', { method: 'POST', body: f }), 'Request sent to the patient.')
    if (r) navigate('/staff/requests')
  }
  return (
    <>
      <PageTitle eyebrow="PATIENT VERIFICATION" title={lab ? 'Upload Lab Reports' : 'Document Upload'} sub="The patient's ID and full name must match. You can upload only after the patient approves, and each approval allows a single upload." />
      <Panel eyebrow="NEW REQUEST" title="Ask the patient for permission">
        <form className="form" onSubmit={submit}>
          <div className="two">
            <Field label="Patient MedShield ID" hint="The patient shares this with you (MS-P-XXXXXXXX)"><input value={f.patient_id} onChange={set('patient_id')} required placeholder="MS-P-…" /></Field>
            <Field label="Patient full name" hint="Must match the ID"><input value={f.patient_name} onChange={set('patient_name')} required /></Field>
          </div>
          <div className="two"><Field label="Report title"><input value={f.title} onChange={set('title')} required minLength={3} placeholder="e.g. Complete blood count – 14 Nov" /></Field>
            <Field label="Category"><select value={f.category} onChange={set('category')}>{CATS.map((c) => <option key={c}>{c}</option>)}</select></Field></div>
          <Field label="Purpose"><input value={f.purpose} onChange={set('purpose')} required minLength={5} maxLength={300} placeholder="e.g. Deliver lab results for tests ordered by Dr Iyer" /></Field>
          <div><button className="btn btn-primary" disabled={busy}>Send request to patient</button></div>
        </form>
      </Panel>
    </>
  )
}

function Requests() {
  const { data, error, loading, reload } = useLoad(() => api('/consents/mine'))
  const [run, busy] = useAction()
  const upload = (c, file) => {
    if (!file) return
    const form = new FormData(); form.append('file', file)
    run(async () => { await api(`/consents/${c.id}/upload`, { method: 'POST', form }); reload() }, 'Report uploaded to the patient’s vault.')
  }
  const withdraw = (c) => run(async () => { await api(`/consents/${c.id}/withdraw`, { method: 'POST' }); reload() }, 'Withdrawn.')
  return (
    <>
      <PageTitle eyebrow="TRACKING" title="Permission Requests & Upload History" />
      <Loading loading={loading} error={error}>{data && data.length === 0 ? <Empty>No requests yet.</Empty> : <div className="stack">{(data || []).map((c) => (
        <div className="item" key={c.id}>
          <div className="row between"><h4>{c.report_title} <span className="muted small">→ {c.patient.name} ({c.patient.id})</span></h4><Status s={c.status} /></div>
          <div className="meta"><span>{c.categories[0]}</span><span>{c.purpose}</span><span>Sent {fmt(c.created_at)}</span>{c.expires_at && <span>Upload window until {fmt(c.expires_at)}</span>}</div>
          {c.status === 'pending' && <div><button className="btn btn-danger-outline btn-sm" onClick={() => withdraw(c)}>Withdraw</button></div>}
          {c.status === 'approved' && <Field label="Patient approved – choose the report file (PDF, JPG, PNG, TXT)"><input type="file" disabled={busy} accept=".pdf,.png,.jpg,.jpeg,.txt" onChange={(e) => upload(c, e.target.files[0])} /></Field>}
          {c.status === 'completed' && <div className="alert ok small">Report delivered.</div>}
        </div>))}</div>}</Loading>
    </>
  )
}
