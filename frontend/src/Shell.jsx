import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react'
import { Link, NavLink, useLocation, useNavigate } from 'react-router-dom'
import { api } from './api.js'
import { useAuth } from './auth.jsx'
import { portalLabel } from './portals.js'
import { BrandMark, Banner, Panel, Status } from './ui.jsx'

/* ---------- notifications built from real server data (no separate backend feature needed) ---------- */
const NotifCtx = createContext({ items: [], count: 0, counts: {}, reload: () => {} })
export const useNotifs = () => useContext(NotifCtx)

async function buildNotifications(user) {
  const items = [], counts = {}
  const add = (id, title, text, to) => items.push({ id, title, text, to })
  if (user.role === 'patient') {
    const [cons, docs] = await Promise.all([api('/consents/incoming'), api('/documents')])
    const pend = cons.filter((c) => c.status === 'pending')
    counts.consents = pend.length
    pend.forEach((c) => add('c' + c.id, c.kind === 'access' ? `${c.requester.name} wants to view your records` : `${c.requester.name} wants to add a report`, c.purpose, '/patient/consents'))
    docs.filter((d) => d.integrity_ok === false).forEach((d) => add('d' + d.id, 'Integrity check failed', `“${d.title}” no longer matches its original fingerprint.`, '/patient/vault'))
  } else if (user.status !== 'active') {
    add('v', 'Awaiting verification', 'An administrator must verify your identity before your portal unlocks.', `/${user.role}`)
  } else if (user.role === 'doctor') {
    const [appts, shares] = await Promise.all([api('/appointments'), api('/shared')])
    const booked = appts.filter((a) => a.status === 'booked')
    counts.appointments = booked.length
    booked.forEach((a) => add('a' + a.id, `New booking from ${a.patient.name}`, `${a.date} at ${a.time} – waiting for your confirmation`, '/doctor/appointments'))
    shares.forEach((s) => add('s' + s.id, `${s.patient.name} shared records with you`, `${s.documents.length} document(s) available until ${new Date(s.expires_at).toLocaleString()}`, '/doctor/shared'))
  } else if (user.role === 'staff') {
    const reqs = await api('/consents/mine')
    const ok = reqs.filter((c) => c.status === 'approved')
    counts.requests = ok.length
    ok.forEach((c) => add('r' + c.id, `${c.patient.name} approved your request`, `Upload “${c.report_title}” before ${new Date(c.expires_at).toLocaleString()}`, '/staff/requests'))
    reqs.filter((c) => c.status === 'rejected').slice(0, 3).forEach((c) => add('x' + c.id, `Request declined`, `${c.patient.name} did not approve “${c.report_title}”`, '/staff/requests'))
  } else if (user.role === 'admin') {
    const s = await api('/admin/stats')
    counts.verifications = s.pending_verifications; counts.alerts = s.open_alerts
    if (s.pending_verifications) add('pv', `${s.pending_verifications} professional(s) awaiting verification`, 'Check their name and licence / staff ID.', '/admin/verifications')
    if (s.open_alerts) add('oa', `${s.open_alerts} open security alert(s)`, 'Review the flagged access patterns.', '/admin/alerts')
  }
  return { items, counts, count: items.length }
}

function useNotifications(user) {
  const [state, setState] = useState({ items: [], counts: {}, count: 0 })
  const { pathname } = useLocation()
  const reload = useCallback(() => buildNotifications(user).then(setState).catch(() => {}), [user])
  useEffect(() => { reload() }, [reload, pathname])
  useEffect(() => { const t = setInterval(reload, 60000); return () => clearInterval(t) }, [reload])
  return { ...state, reload }
}

/* ---------- shell ---------- */
export default function Shell({ role, nav, title, children }) {
  const { user, signOut } = useAuth()
  const navigate = useNavigate()
  const [open, setOpen] = useState(false)
  const [bell, setBell] = useState(false)
  const bellRef = useRef(null)
  const notifs = useNotifications(user)
  const { pathname } = useLocation()
  useEffect(() => { setOpen(false); setBell(false) }, [pathname])
  useEffect(() => {
    const h = (e) => { if (bellRef.current && !bellRef.current.contains(e.target)) setBell(false) }
    const k = (e) => e.key === 'Escape' && setBell(false)
    document.addEventListener('mousedown', h); document.addEventListener('keydown', k)
    return () => { document.removeEventListener('mousedown', h); document.removeEventListener('keydown', k) }
  }, [])
  const out = async () => { await signOut(); navigate(`/${role}/login`) }
  const here = nav.find((n) => n.to && (n.to === pathname || (n.to !== `/${role}` && pathname.startsWith(n.to))))
  return (
    <div className="app-body" data-role={role}>
      <div className="app-shell">
        <aside className={`sidebar ${open ? 'open' : ''}`} id="sidebar">
          <Link className="brand sidebar-brand" to="/"><BrandMark /><span>MedShield<small>Your Health. Your Data. Your Security.</small></span></Link>
          <div className="workspace-label">WORKSPACE</div>
          <nav className="side-nav" aria-label="Main">
            {nav.map((n, i) => n.section ? <div key={i} className="nav-section">{n.section.toUpperCase()}</div> : n.action ? (
              <a key={i} className="nav-link" href="#" onClick={(e) => { e.preventDefault(); n.action() }}><span className="nav-icon">{n.icon}</span><span>{n.label}</span></a>
            ) : (
              <NavLink key={n.to} to={n.to} end={n.to === `/${role}`} className={({ isActive }) => 'nav-link' + (isActive ? ' active' : '')}>
                <span className="nav-icon">{n.icon}</span><span>{n.label}</span>
                {n.badge && (n.badge === 'total' ? notifs.count : notifs.counts[n.badge]) > 0 && <b className="nav-badge">{n.badge === 'total' ? notifs.count : notifs.counts[n.badge]}</b>}
              </NavLink>
            ))}
          </nav>
          <div className="sidebar-bottom">
            <div className="secure-note"><span>◈</span><div><b>Secure workspace</b><small>Protected session</small></div></div>
            <a className="nav-link logout-link" href="#" onClick={(e) => { e.preventDefault(); out() }}><span className="nav-icon">↪</span><span>Logout</span></a>
          </div>
        </aside>
        <div className="main-area">
          <header className="topbar">
            <button className="icon-btn menu-toggle" onClick={() => setOpen(!open)} aria-label="Menu">☰</button>
            <div className="breadcrumb">Workspace <span>/</span> <b>{title || (here && here.label) || 'Dashboard'}</b></div>
            <div className="top-actions">
              <div className="notif-wrap" ref={bellRef}>
                <button className="icon-btn" onClick={() => setBell(!bell)} aria-label={`Notifications (${notifs.count})`} aria-expanded={bell}>♧{notifs.count > 0 && <i className="notification-dot" />}</button>
                {bell && (
                  <div className="notif-menu" role="menu">
                    <header>Notifications {notifs.count > 0 && <span className="muted small">· {notifs.count}</span>}</header>
                    {notifs.items.length === 0 ? <div className="none">You are all caught up.</div> : notifs.items.slice(0, 6).map((n) => <Link key={n.id} to={n.to}><b>{n.title}</b>{n.text}</Link>)}
                    <Link to={`/${role}/notifications`} style={{ textAlign: 'center', color: '#1689e8', fontWeight: 700 }}>View all notifications</Link>
                  </div>
                )}
              </div>
              <button className="profile-button" onClick={() => navigate(`/${role}/profile`)} aria-label="My profile">
                <span className="avatar">{(user.name || '?').replace(/^dr\.?\s+/i, '')[0].toUpperCase()}</span>
                <span><b>{user.name}</b><small>{portalLabel(user)} · {user.public_id}</small></span><span>⌄</span>
              </button>
            </div>
          </header>
          <NotifCtx.Provider value={notifs}>
            <main className="content">{children}<footer className="app-footer">© 2026 MedShield · Your Health. Your Data. Your Security.</footer></main>
          </NotifCtx.Provider>
        </div>
      </div>
    </div>
  )
}

export function NotificationsPage() {
  const { items } = useNotifs()
  return (
    <Panel eyebrow="WORKSPACE" title="Notifications">
      {items.length === 0 ? <div className="empty">You are all caught up.</div> : (
        <div className="stack">{items.map((n) => <Link key={n.id} to={n.to} className="item"><h4>{n.title}</h4><div className="meta"><span>{n.text}</span></div></Link>)}</div>
      )}
    </Panel>
  )
}

// Doctors and hospital/lab staff see only this until an administrator verifies them.
export function PendingGate({ user }) {
  const rejected = user.status === 'rejected'
  return (
    <>
      <Banner eyebrow="VERIFICATION REQUIRED" title={rejected ? 'Verification was not approved' : 'Your account is awaiting verification'} sub="An administrator must confirm your identity before this portal unlocks." symbol="◈" />
      <Panel eyebrow="YOUR APPLICATION" title="Status" className="" >
        <div className="stack">
          <div className={`alert ${rejected ? 'err' : 'warn'}`}>{rejected ? `Your verification was rejected. ${user.status_note || ''}` : 'Your account is pending administrator verification. Once it is approved, sign out and sign in again to open the full portal.'}</div>
          <dl className="kv">
            <dt>Name</dt><dd>{user.name}</dd>
            <dt>MedShield ID</dt><dd className="mono">{user.public_id}</dd>
            <dt>{user.role === 'doctor' ? 'Licence ID' : 'Staff ID'}</dt><dd className="mono">{user.reg_id}</dd>
            {user.specialty && <><dt>Specialty</dt><dd>{user.specialty}</dd></>}
            <dt>{user.role === 'doctor' ? 'Hospital' : 'Organisation'}</dt><dd>{user.hospital || '–'}</dd>
            <dt>Status</dt><dd><Status s={user.status} /></dd>
          </dl>
        </div>
      </Panel>
    </>
  )
}
