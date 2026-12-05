import { useState } from 'react'
import { Link, Route, Routes } from 'react-router-dom'
import { api } from '../api.js'
import { useAuth } from '../auth.jsx'
import { ActivityChart, Ring, Timeline } from '../charts.jsx'
import { openCompanion } from '../Companion.jsx'
import Shell, { NotificationsPage } from '../Shell.jsx'
import { Banner, Empty, Field, Loading, Modal, PageTitle, Panel, Stat, Status, Tabs, firstName, fmt, useAction, useLoad } from '../ui.jsx'
import { ProfilePage } from './Common.jsx'

const NAV = [
  { to: '/admin', label: 'Dashboard', icon: '▦' },
  { section: 'Hospital administration' },
  { to: '/admin/verifications', label: 'Doctor & Staff Verification', icon: '✓', badge: 'verifications' },
  { to: '/admin/users', label: 'User Management', icon: '♙' },
  { to: '/admin/admins', label: 'Administrators', icon: '⌂' },
  { section: 'Security' },
  { to: '/admin/alerts', label: 'Security Alerts', icon: '⬡', badge: 'alerts' },
  { to: '/admin/risk', label: 'Risk Analysis', icon: '✧' },
  { to: '/admin/audit', label: 'Audit Logs', icon: '◈' },
  { section: 'Account' },
{ label: 'AI Assistant', icon: '✧', action: openCompanion },
  { to: '/admin/notifications', label: 'Notifications', icon: '♧', badge: 'total' },
  { to: '/admin/profile', label: 'My Profile', icon: '⚙' },
]

export default function AdminApp() {
  return (
    <Shell role="admin" nav={NAV}>
      <Routes>
        <Route index element={<Dashboard />} />
        <Route path="verifications" element={<Verifications />} />
        <Route path="users" element={<Users />} />
        <Route path="alerts" element={<Alerts />} />
        <Route path="risk" element={<Risk />} />
        <Route path="audit" element={<Audit />} />
        <Route path="admins" element={<Admins />} />
        <Route path="notifications" element={<NotificationsPage />} />
        <Route path="profile" element={<ProfilePage />} />
      </Routes>
    </Shell>
  )
}

function Dashboard() {
  const { user } = useAuth()
  const st = useLoad(() => api('/admin/stats'))
  const al = useLoad(() => api('/admin/alerts?status=open'))
  const au = useLoad(() => api('/admin/audit?limit=500'))
  const ch = useLoad(() => api('/admin/audit/verify'))
  const s = st.data, u = (s && s.users) || {}
  const alerts = al.data || []
  return (
    <>
      <Banner title={`Welcome, ${firstName(user.name)}`} sub="Verify professionals and monitor security. Administrators cannot open patients' medical documents." symbol="⬡" />
      <section className="stats-grid">
        <Stat icon="✓" color="orange" label="Pending Verifications" value={s ? s.pending_verifications : '–'} />
        <Stat icon="⬡" color="red" label="Open Security Alerts" value={s ? s.open_alerts : '–'} />
        <Stat icon="⚠" color="orange" label="High-Risk Alerts" value={al.data ? alerts.filter((a) => a.severity === 'high').length : '–'} />
        <Stat icon="⌁" color="purple" label="Blocked Attempts (24 h)" value={s ? s.denied_24h : '–'} />
      </section>
      <section className="stats-grid">
        <Stat icon="♡" color="blue" label="Patients" value={s ? u.patient || 0 : '–'} />
        <Stat icon="✚" color="green" label="Doctors" value={s ? u.doctor || 0 : '–'} />
        <Stat icon="▣" color="blue" label="Hospital / Lab Staff" value={s ? u.staff || 0 : '–'} />
        <Stat icon="▤" color="purple" label="Encrypted Documents" value={s ? s.documents : '–'} />
      </section>
      <section className="dashboard-grid">
        <Panel eyebrow="WORKSPACE ACTIVITY" title="Recent Security Alerts" className="main-panel" action={<Link className="outline-btn" to="/admin/alerts">View all ↗</Link>}>
          <Loading loading={al.loading} error={al.error}>
            {alerts.length === 0 ? <Empty>No open alerts.</Empty> : (
              <div className="table-wrap"><table className="wrap"><thead><tr><th>Subject</th><th>Why it was flagged</th><th>When</th><th>Severity</th></tr></thead><tbody>
                {alerts.slice(0, 5).map((a) => <tr key={a.id}><td>{a.user}</td><td className="wrapcell">{a.reasons[0]}</td><td style={{ whiteSpace: 'nowrap' }}>{fmt(a.ts)}</td><td><Status s={a.severity} /></td></tr>)}
              </tbody></table></div>
            )}
          </Loading>
        </Panel>
        <Panel eyebrow="INTEGRITY" title="System Health" className="side-panel">
          <p className="side-description">The audit log is a hash chain: editing any past entry breaks every later hash, which this check detects.</p>
          <Ring percent={ch.data ? (ch.data.ok ? 100 : 0) : null} title={ch.data ? (ch.data.ok ? 'Audit chain intact' : 'Tampering detected') : 'Checking…'} sub={ch.data ? `${ch.data.checked} entries verified` : ''} />
          <div className="quick-actions"><h3>Quick Actions</h3>
            <Link className="quick-action" to="/admin/verifications"><span>＋</span>Verify doctors and staff<b>→</b></Link>
            <Link className="quick-action" to="/admin/alerts"><span>＋</span>Review security alerts<b>→</b></Link>
            <Link className="quick-action" to="/admin/audit"><span>＋</span>Open audit log<b>→</b></Link>
          </div>
        </Panel>
      </section>
      <section className="bottom-grid">
        <Panel eyebrow="INSIGHTS" title="Security activity"><ActivityChart events={(au.data || []).map((r) => r.ts)} label="audited events" /></Panel>
        <Panel eyebrow="LATEST UPDATES" title="Recent activity" className="activity-panel">
          <Timeline items={(au.data || []).slice(0, 4).map((r) => ({ title: `${r.action}${r.outcome === 'denied' ? ' (denied)' : ''}`, sub: `${r.actor} · ${fmt(r.ts)}` }))} empty="No activity recorded yet." />
        </Panel>
      </section>
    </>
  )
}

function Verifications() {
  const [tab, setTab] = useState('pending')
  const { data, error, loading, reload } = useLoad(() => api(`/admin/verifications?status=${tab}`), [tab])
  const [target, setTarget] = useState(null)
  return (
    <>
      <PageTitle eyebrow="HOSPITAL ADMINISTRATION" title="Doctor & Staff Verification" sub="Check the name and licence / staff ID against the official register before approving. Unverified professionals cannot use their portal and are hidden from patients." />
      <Tabs tabs={[['pending', 'Pending'], ['active', 'Approved'], ['rejected', 'Rejected'], ['all', 'All']]} value={tab} onChange={setTab} />
      <Loading loading={loading} error={error}>{data && data.length === 0 ? <Empty>Nothing in this list.</Empty> : <div className="stack">{(data || []).map((u) => (
        <div className="item" key={u.id}>
          <div className="row between"><h4>{u.name} <span className="muted small">· {u.role === 'doctor' ? 'Doctor' : (u.profile.org_type === 'hospital' ? 'Hospital staff' : 'Laboratory staff')}</span></h4><Status s={u.status} /></div>
          <dl className="kv">
            <dt>MedShield ID</dt><dd className="mono">{u.public_id}</dd>
            <dt>{u.role === 'doctor' ? 'Licence ID' : 'Staff ID'}</dt><dd className="mono"><b>{u.reg_id}</b></dd>
            {u.specialty && <><dt>Specialty</dt><dd>{u.specialty}</dd></>}
            <dt>{u.role === 'doctor' ? 'Hospital' : 'Organisation'}</dt><dd>{u.hospital || '–'}{u.profile.org_type ? ` (${u.profile.org_type})` : ''}</dd>
            <dt>Email / phone</dt><dd>{u.email} {u.phone && `· ${u.phone}`}</dd>
            {u.profile.experience_years ? <><dt>Experience</dt><dd>{u.profile.experience_years} years</dd></> : null}
            {u.profile.designation ? <><dt>Designation</dt><dd>{u.profile.designation}</dd></> : null}
            <dt>Registered</dt><dd>{fmt(u.created_at)}</dd>
            {u.status_note && <><dt>Note</dt><dd>{u.status_note}</dd></>}
          </dl>
          {u.status !== 'active' && u.status !== 'suspended' && <div className="row"><button className="btn btn-primary btn-sm" onClick={() => setTarget({ u, decision: 'approve' })}>Approve</button>{u.status === 'pending' && <button className="btn btn-danger-outline btn-sm" onClick={() => setTarget({ u, decision: 'reject' })}>Reject…</button>}</div>}
          {u.status === 'active' && <div><button className="btn btn-danger-outline btn-sm" onClick={() => setTarget({ u, decision: 'reject' })}>Revoke verification…</button></div>}
        </div>))}</div>}</Loading>
      {target && <DecideModal {...target} onClose={() => setTarget(null)} done={() => { setTarget(null); reload() }} />}
    </>
  )
}

function DecideModal({ u, decision, onClose, done }) {
  const [note, setNote] = useState('')
  const [run, busy] = useAction()
  const go = async () => { const r = await run(() => api(`/admin/users/${u.id}/verify`, { method: 'POST', body: { decision, note } }), decision === 'approve' ? 'Verified.' : 'Rejected.'); if (r) done() }
  return (
    <Modal title={`${decision === 'approve' ? 'Approve' : 'Reject'} ${u.name}`} onClose={onClose}>
      <div className="stack">
        <div className="alert info small">{u.role === 'doctor' ? 'Licence' : 'Staff'} ID: <b className="mono">{u.reg_id}</b> · {u.hospital || 'no organisation given'}</div>
        <Field label={decision === 'approve' ? 'Note (optional)' : 'Reason (required, shown to the applicant)'}><textarea value={note} onChange={(e) => setNote(e.target.value)} maxLength={300} /></Field>
        <div className="row end"><button className="btn btn-outline" onClick={onClose}>Cancel</button><button className={`btn ${decision === 'reject' ? 'btn-danger' : 'btn-primary'}`} disabled={busy || (decision === 'reject' && !note.trim())} onClick={go}>{decision === 'approve' ? 'Approve & verify' : 'Reject'}</button></div>
      </div>
    </Modal>
  )
}

function Users() {
  const [q, setQ] = useState('')
  const [role, setRole] = useState('')
  const { data, error, loading, reload } = useLoad(() => api(`/admin/users?q=${encodeURIComponent(q)}&role=${role}`), [role])
  const [run] = useAction()
  const toggle = (u) => run(async () => { await api(`/admin/users/${u.id}/${u.status === 'suspended' ? 'reinstate' : 'suspend'}`, { method: 'POST' }); reload() }, u.status === 'suspended' ? 'Reinstated.' : 'Suspended – their sessions were ended.')
  return (
    <>
      <PageTitle eyebrow="HOSPITAL ADMINISTRATION" title="User Management" />
      <Panel><form className="row" onSubmit={(e) => { e.preventDefault(); reload() }}>
        <input style={{ flex: '2 1 220px' }} value={q} onChange={(e) => setQ(e.target.value)} placeholder="Name, email, MedShield ID or licence ID" aria-label="Search users" />
        <select style={{ flex: '1 1 140px' }} value={role} onChange={(e) => setRole(e.target.value)} aria-label="Role"><option value="">All roles</option><option value="patient">Patients</option><option value="doctor">Doctors</option><option value="staff">Staff</option><option value="admin">Admins</option></select>
        <button className="btn btn-primary">Search</button></form></Panel>
      <Loading loading={loading} error={error}><Panel><div className="table-wrap"><table><thead><tr><th>Name</th><th>Role</th><th>IDs</th><th>Status</th><th>Last sign-in</th><th /></tr></thead><tbody>
        {(data || []).map((u) => <tr key={u.id}><td><b>{u.name}</b><div className="muted small">{u.email}</div></td><td>{u.role}</td><td className="mono">{u.public_id}{u.reg_id && <div>{u.reg_id}</div>}</td><td><Status s={u.status} /></td><td>{fmt(u.last_login)}</td>
          <td>{u.role !== 'admin' && <button className={`btn btn-sm ${u.status === 'suspended' ? 'btn-primary' : 'btn-danger-outline'}`} onClick={() => toggle(u)}>{u.status === 'suspended' ? 'Reinstate' : 'Suspend'}</button>}</td></tr>)}
      </tbody></table></div></Panel></Loading>
    </>
  )
}

function Alerts() {
  const [tab, setTab] = useState('open')
  const { data, error, loading, reload } = useLoad(() => api(`/admin/alerts?status=${tab}`), [tab])
  const [run] = useAction()
  const review = (a) => run(async () => { await api(`/admin/alerts/${a.id}/review`, { method: 'POST' }); reload() }, 'Marked reviewed.')
  return (
    <>
      <PageTitle eyebrow="SECURITY" title="Security Alerts" sub="Raised by the Isolation Forest model when access patterns look unusual, and when a document fails its integrity check. An alert is a prompt for human review – it does not prove misuse and never blocks anyone by itself." />
      <Tabs tabs={[['open', 'Open'], ['reviewed', 'Reviewed'], ['all', 'All']]} value={tab} onChange={setTab} />
      <Loading loading={loading} error={error}>{data && data.length === 0 ? <Empty>No alerts.</Empty> : <div className="stack">{(data || []).map((a) => (
        <div className="item" key={a.id}>
          <div className="row between"><h4>{a.user}</h4><span className="row"><Status s={a.severity} /><span className="status muted">{a.source.replace('_', ' ')}</span><Status s={a.status} /></span></div>
          <ul style={{ margin: 0, paddingLeft: 20, fontSize: 13 }}>{a.reasons.map((r, i) => <li key={i}>{r}</li>)}</ul>
          <div className="meta"><span>{fmt(a.ts)}</span><span>anomaly score {a.score}</span></div>
          {a.status === 'open' && <div><button className="btn btn-primary btn-sm" onClick={() => review(a)}>Mark reviewed</button></div>}
        </div>))}</div>}</Loading>
    </>
  )
}

function Risk() {
  const [run, busy] = useAction()
  const [ev, setEv] = useState(null)
  const [sim, setSim] = useState(null)
  const evaluate = () => run(async () => setEv(await api('/admin/ai/evaluation')))
  const simulate = () => run(async () => setSim(await api('/admin/ai/simulate', { method: 'POST' })), 'Scenarios run. Flagged ones appear under Security Alerts as “simulation”.')
  return (
    <>
      <PageTitle eyebrow="SECURITY" title="Risk Analysis" sub="The anomaly model starts from a synthetic baseline of normal behaviour. It is a prototype: validate it on authorised real data before any real deployment." />
      <Panel eyebrow="MODEL" title="Isolation Forest" action={<span className="row"><button className="btn btn-outline btn-sm" disabled={busy} onClick={evaluate}>Evaluate model</button><button className="btn btn-primary btn-sm" disabled={busy} onClick={simulate}>Run synthetic test scenarios</button></span>}>
        <p className="side-description" style={{ margin: 0 }}>Per-hour features: record accesses, distinct patients, blocked attempts, off-hours activity and megabytes downloaded. Simulated alerts use no real data and are labelled “simulation”.</p>
        {ev && <div className="stack" style={{ marginTop: 14 }}>
          <div className="row"><span className="status info">precision {ev.precision}</span><span className="status info">recall {ev.recall}</span></div>
          <div className="table-wrap"><table><thead><tr><th>Scenario</th><th>Cases</th><th>Flagged</th><th>Rate</th></tr></thead><tbody>{Object.entries(ev.scenarios).map(([k, v]) => <tr key={k}><td>{k.replace(/_/g, ' ')}</td><td>{v.n}</td><td>{v.flagged}</td><td>{(v.rate * 100).toFixed(0)}%</td></tr>)}</tbody></table></div>
          <div className="alert warn small">{ev.note}</div></div>}
        {sim && <div className="table-wrap" style={{ marginTop: 14 }}><table><thead><tr><th>Scenario</th><th>Accesses/h</th><th>Patients</th><th>Denied</th><th>Off-hours</th><th>MB</th><th>Model</th></tr></thead><tbody>{sim.map((s) => <tr key={s.scenario}><td>{s.scenario.replace(/_/g, ' ')}</td><td>{s.features.accesses_1h}</td><td>{s.features.distinct_patients_1h}</td><td>{s.features.denied_1h}</td><td>{s.features.off_hours ? 'yes' : 'no'}</td><td>{s.features.mb_1h.toFixed(1)}</td><td>{s.flagged ? <span className="status danger">flagged</span> : <span className="status success">normal</span>}</td></tr>)}</tbody></table></div>}
      </Panel>
    </>
  )
}

function Audit() {
  const [outcome, setOutcome] = useState('')
  const [action, setAction] = useState('')
  const { data, error, loading, reload } = useLoad(() => api(`/admin/audit?limit=200&outcome=${outcome}&action=${encodeURIComponent(action)}`), [outcome])
  const [chain, setChain] = useState(null)
  const [run, busy] = useAction()
  return (
    <>
      <PageTitle eyebrow="SECURITY" title="Audit Logs" sub="Every important action is recorded in a hash chain, so edits to history can be detected." />
      <Panel><div className="row between"><form className="row" onSubmit={(e) => { e.preventDefault(); reload() }}>
        <select value={outcome} onChange={(e) => setOutcome(e.target.value)} style={{ width: 150 }} aria-label="Outcome"><option value="">All outcomes</option><option value="success">Success</option><option value="denied">Denied</option></select>
        <input value={action} onChange={(e) => setAction(e.target.value)} placeholder="Action prefix, e.g. document" style={{ width: 220 }} aria-label="Action prefix" /><button className="btn btn-primary btn-sm">Filter</button></form>
        <button className="btn btn-outline btn-sm" disabled={busy} onClick={() => run(async () => setChain(await api('/admin/audit/verify')))}>Verify chain integrity</button></div>
        {chain && <div className={`alert ${chain.ok ? 'ok' : 'err'}`} style={{ marginTop: 12 }}>{chain.ok ? `Chain intact – ${chain.checked} entries verified.` : `TAMPERING DETECTED at entry #${chain.broken_at} (${chain.checked} entries were fine before it).`}</div>}</Panel>
      <Loading loading={loading} error={error}><Panel><div className="table-wrap"><table className="wrap"><thead><tr><th>#</th><th>Time</th><th>Actor</th><th>Action</th><th>Patient</th><th>Detail</th><th>Result</th><th>IP</th></tr></thead><tbody>
        {(data || []).map((r) => <tr key={r.id}><td>{r.id}</td><td style={{ whiteSpace: 'nowrap' }}>{fmt(r.ts)}</td><td>{r.actor}<div className="muted small">{r.role}</div></td><td>{r.action}</td><td className="mono">{r.patient}</td><td className="wrapcell">{r.target} {r.detail}</td><td><Status s={r.outcome} /></td><td className="mono">{r.ip}</td></tr>)}
      </tbody></table></div></Panel></Loading>
    </>
  )
}

function Admins() {
  const [f, setF] = useState({ name: '', email: '', phone: '', password: '' })
  const [run, busy] = useAction()
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  const submit = async (e) => { e.preventDefault(); const r = await run(() => api('/admin/admins', { method: 'POST', body: f }), 'Administrator created.'); if (r) setF({ name: '', email: '', phone: '', password: '' }) }
  return (
    <>
      <PageTitle eyebrow="HOSPITAL ADMINISTRATION" title="Administrators" sub="Add another administrator. Only existing administrators can do this." />
      <Panel><form className="form" onSubmit={submit}>
        <div className="two"><Field label="Full name"><input value={f.name} onChange={set('name')} required minLength={2} /></Field><Field label="Phone"><input value={f.phone} onChange={set('phone')} /></Field></div>
        <div className="two"><Field label="Email"><input type="email" value={f.email} onChange={set('email')} required /></Field><Field label="Temporary password" hint="10+ characters, letters and digits"><input type="password" value={f.password} onChange={set('password')} required minLength={10} autoComplete="new-password" /></Field></div>
        <div><button className="btn btn-primary" disabled={busy}>Create administrator</button></div></form></Panel>
    </>
  )
}
