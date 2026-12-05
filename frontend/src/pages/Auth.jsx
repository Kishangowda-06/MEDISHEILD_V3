import { useEffect, useState } from 'react'
import { Link, Navigate, useNavigate, useSearchParams } from 'react-router-dom'
import { api } from '../api.js'
import { useAuth } from '../auth.jsx'
import { FLAVOR_LABEL, PORTALS, ROLE_META, staffFlavor } from '../portals.js'
import { BrandMark, Field, useAction } from '../ui.jsx'

function TopNav() {
  return <header className="landing-nav"><Link className="brand" to="/"><BrandMark /><span>MedShield<small>Your Health. Your Data. Your Security.</small></span></Link><span className="eyebrow">HEALTHCARE SECURITY PLATFORM</span></header>
}

export function Landing() {
  return (
    <div className="landing-body">
      <TopNav />
      <main className="landing-wrap">
        <section className="hero">
          <div className="hero-copy">
            <span className="pill"><i className="dot" /> Secure healthcare ecosystem</span>
            <h1>Your health deserves<br /><span>smarter protection.</span></h1>
            <p>One connected platform for secure medical records, smart appointments, patient consent and intelligent healthcare security.</p>
            <a className="btn btn-primary" href="#portals">Explore portals →</a>
          </div>
          <div className="hero-art" aria-hidden>
            <div className="orbit orbit-one" /><div className="orbit orbit-two" /><div className="shield-art">✚</div>
            <div className="float-card float-top">● Data protected</div><div className="float-card float-bottom">⌁ Smart healthcare</div>
          </div>
        </section>
        <section id="portals" className="portal-section">
          <div className="section-heading"><div><span className="eyebrow">ROLE-BASED ACCESS</span><h2>Choose your workspace</h2></div><p>Each portal has its own sign-in.</p></div>
          <div className="portal-grid">
            {PORTALS.map((p) => (
              <div key={p.key} className="portal-card">
                <span className="portal-icon">{p.icon}</span><h3>{p.title}</h3><p>{p.desc}</p>
                <Link className="card-link" to={`/${p.role}/login${p.q}`}>Sign in →</Link>
                {p.role !== 'admin' && <span className="card-sub">New here? <Link to={`/${p.role}/register${p.q}`}>Create an account</Link></span>}
              </div>
            ))}
          </div>
        </section>
        <section className="feature-row">
          <div><b>Consent-based sharing</b>Doctors request access; you approve specific documents for a limited time and can revoke instantly.</div>
          <div><b>Encrypted + fingerprinted</b>Every file is encrypted at rest and its SHA-256 fingerprint is re-checked each time it is opened.</div>
          <div><b>Verified professionals</b>Doctors and lab/hospital staff are verified by an administrator against their name and licence / staff ID.</div>
          <div><b>AI anomaly monitoring</b>Unusual access patterns raise alerts for review – monitoring never grants or blocks access.</div>
        </section>
        <footer className="landing-footer">© 2026 MedShield · Healthcare security platform</footer>
      </main>
    </div>
  )
}

function OtherPortals({ current }) {
  return (
    <div className="other-portals">
      <span>Other portals:</span>
      {PORTALS.filter((p) => p.key !== current).map((p) => <Link key={p.key} to={`/${p.role}/login${p.q}`}>{p.title.replace(' Portal', '')}</Link>)}
      <Link to="/">Home</Link>
    </div>
  )
}

function portalKey(role, type, view) {
  if (role === 'staff') return type === 'hospital' ? 'hospital' : 'laboratory'
  if (role === 'admin') return view === 'security' ? 'security-admin' : 'hospital-admin'
  return role
}

export function Login({ role }) {
  const { user, signIn } = useAuth()
  const navigate = useNavigate()
  const [sp] = useSearchParams()
  const type = sp.get('type') === 'hospital' ? 'hospital' : 'laboratory'
  const view = sp.get('view') === 'security' ? 'security' : 'hospital'
  const [f, setF] = useState({ email: '', password: '' })
  const [err, setErr] = useState('')
  const [run, busy] = useAction()
  const [needsSetup, setNeedsSetup] = useState(false)
  useEffect(() => { if (role === 'admin') api('/auth/setup-status', { auth: false }).then((r) => setNeedsSetup(r.needs_admin_setup)).catch(() => {}) }, [role])
  const key = portalKey(role, type, view)
  const P = PORTALS.find((p) => p.key === key)
  const home = role === 'admin' && view === 'security' ? '/admin/alerts' : `/${role}`
  if (user && user.role === role) return <Navigate to={home} replace />
  const submit = async (e) => {
    e.preventDefault(); setErr('')
    const r = await run(() => api(`/auth/login/${role}`, { method: 'POST', body: f, auth: false }).catch((x) => { setErr(x.message); throw x }), undefined, true)
    if (!r) return
    if (role === 'staff' && staffFlavor(r.user) !== type) {
      // right role, but registered as the other kind of organisation: send them to the matching portal
      await api('/auth/logout', { method: 'POST', token: r.token }).catch(() => {})
      return setErr(`This account is registered as ${FLAVOR_LABEL[staffFlavor(r.user)]}. Please use the ${FLAVOR_LABEL[staffFlavor(r.user)]} portal.`)
    }
    signIn(r.token, r.user); navigate(home)
  }
  return (
    <div className="auth-body">
      <TopNav />
      <div className="auth-wrap">
        <form className="auth-card" onSubmit={submit}>
          <div className="auth-head"><span className="portal-icon">{P.icon}</span><div><h1>{P.title.replace(' Portal', '')} sign in</h1><small>MedShield secure portal</small></div></div>
          {err && <div className="alert err" role="alert">{err}</div>}
          <Field label="Email"><input type="email" value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} required autoComplete="username" autoFocus /></Field>
          <Field label="Password"><input type="password" value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} required autoComplete="current-password" /></Field>
          <button className="btn btn-primary btn-block" disabled={busy}>{busy ? 'Signing in…' : 'Sign in'}</button>
          {role !== 'admin' && <div className="small">New here? <Link to={`/${role}/register${P.q}`}>Create an account</Link></div>}
          {(role === 'doctor' || role === 'staff') && <div className="small muted">Accounts must be verified by an administrator before the portal unlocks.</div>}
          {role === 'admin' && needsSetup && <div className="alert info small">No administrator exists yet. <Link to="/admin/setup">Create the first administrator</Link></div>}
          <OtherPortals current={key} />
        </form>
      </div>
    </div>
  )
}

const BLOOD = ['', 'A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-']
export function Register({ role }) {
  const { signIn } = useAuth()
  const navigate = useNavigate()
  const [sp] = useSearchParams()
  const type = sp.get('type') === 'hospital' ? 'hospital' : 'laboratory'
  const [f, setF] = useState({})
  const [pw2, setPw2] = useState('')
  const [err, setErr] = useState('')
  const [run, busy] = useAction()
  const key = portalKey(role, type)
  const P = PORTALS.find((p) => p.key === key)
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  const submit = async (e) => {
    e.preventDefault(); setErr('')
    if (f.password !== pw2) return setErr('Passwords do not match.')
    const body = { ...f }
    if (role === 'staff') body.org_type = f.org_type || (type === 'hospital' ? 'hospital' : 'laboratory')
    if (body.experience_years !== undefined) body.experience_years = Number(body.experience_years) || 0
    if (body.fee !== undefined) body.fee = Number(body.fee) || 0
    const r = await run(() => api(`/auth/register/${role}`, { method: 'POST', body, auth: false }).catch((x) => { setErr(x.message); throw x }), undefined, true)
    if (r) { signIn(r.token, r.user); navigate(`/${role}`) }
  }
  return (
    <div className="auth-body">
      <TopNav />
      <div className="auth-wrap">
        <form className="auth-card wide" onSubmit={submit}>
          <div className="auth-head"><span className="portal-icon">{P.icon}</span><div><h1>Create {P.title.replace(' Portal', '').toLowerCase()} account</h1><small>MedShield secure portal</small></div></div>
          {role !== 'patient' && <div className="alert warn small">Your name and {role === 'doctor' ? 'medical licence ID' : 'staff / registration ID'} will be checked by an administrator. The portal stays locked until you are verified.</div>}
          {err && <div className="alert err" role="alert">{err}</div>}
          <div className="form">
            <div className="two"><Field label="Full name"><input value={f.name || ''} onChange={set('name')} required minLength={2} /></Field><Field label="Phone"><input value={f.phone || ''} onChange={set('phone')} /></Field></div>
            <Field label="Email"><input type="email" value={f.email || ''} onChange={set('email')} required autoComplete="username" /></Field>
            {role === 'patient' && <>
              <div className="three">
                <Field label="Date of birth"><input type="date" value={f.dob || ''} onChange={set('dob')} max={new Date().toISOString().slice(0, 10)} /></Field>
                <Field label="Gender"><select value={f.gender || ''} onChange={set('gender')}><option value="">–</option><option>Female</option><option>Male</option><option>Other</option></select></Field>
                <Field label="Blood group"><select value={f.blood_group || ''} onChange={set('blood_group')}>{BLOOD.map((b) => <option key={b} value={b}>{b || '–'}</option>)}</select></Field>
              </div>
              <Field label="Address"><input value={f.address || ''} onChange={set('address')} /></Field>
              <Field label="Emergency contact"><input value={f.emergency_contact || ''} onChange={set('emergency_contact')} placeholder="Name and phone" /></Field>
            </>}
            {role === 'doctor' && <>
              <div className="two">
                <Field label="Medical licence / registration ID" hint="Exactly as on your council certificate"><input value={f.license_id || ''} onChange={set('license_id')} required minLength={3} /></Field>
                <Field label="Specialty"><input value={f.specialty || ''} onChange={set('specialty')} required placeholder="e.g. Cardiology" /></Field>
              </div>
              <div className="two"><Field label="Hospital / clinic"><input value={f.hospital || ''} onChange={set('hospital')} /></Field><Field label="Languages spoken"><input value={f.languages || ''} onChange={set('languages')} placeholder="English, Kannada, Hindi" /></Field></div>
              <div className="two"><Field label="Years of experience"><input type="number" min="0" max="70" value={f.experience_years ?? ''} onChange={set('experience_years')} /></Field><Field label="Consultation fee (₹)"><input type="number" min="0" value={f.fee ?? ''} onChange={set('fee')} /></Field></div>
              <Field label="Short bio"><textarea value={f.bio || ''} onChange={set('bio')} maxLength={600} /></Field>
            </>}
            {role === 'staff' && <>
              <div className="two"><Field label="Staff / registration ID"><input value={f.staff_id || ''} onChange={set('staff_id')} required minLength={3} /></Field><Field label="Designation"><input value={f.designation || ''} onChange={set('designation')} placeholder={type === 'hospital' ? 'e.g. Records officer' : 'e.g. Lab technician'} /></Field></div>
              <div className="two"><Field label={type === 'hospital' ? 'Hospital name' : 'Laboratory name'}><input value={f.org_name || ''} onChange={set('org_name')} required /></Field>
                <Field label="Organisation type"><select value={f.org_type || (type === 'hospital' ? 'hospital' : 'laboratory')} onChange={set('org_type')}>
                  {type === 'hospital' ? <option value="hospital">Hospital</option> : <><option value="laboratory">Laboratory</option><option value="diagnostic centre">Diagnostic centre</option></>}</select></Field></div>
            </>}
            <div className="two">
              <Field label="Password" hint="10+ characters, letters and digits"><input type="password" value={f.password || ''} onChange={set('password')} required minLength={10} autoComplete="new-password" /></Field>
              <Field label="Confirm password"><input type="password" value={pw2} onChange={(e) => setPw2(e.target.value)} required autoComplete="new-password" /></Field>
            </div>
          </div>
          <button className="btn btn-primary btn-block" disabled={busy}>{busy ? 'Creating…' : 'Create account'}</button>
          <div className="small">Already registered? <Link to={`/${role}/login${P.q}`}>Sign in</Link></div>
          <OtherPortals current={key} />
        </form>
      </div>
    </div>
  )
}

export function AdminSetup() {
  const { signIn } = useAuth()
  const navigate = useNavigate()
  const [state, setState] = useState(null)
  const [f, setF] = useState({})
  const [err, setErr] = useState('')
  const [run, busy] = useAction()
  useEffect(() => { api('/auth/setup-status', { auth: false }).then(setState).catch((e) => setErr(e.message)) }, [])
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  const submit = async (e) => {
    e.preventDefault(); setErr('')
    const r = await run(() => api('/auth/admin/setup', { method: 'POST', body: f, auth: false }).catch((x) => { setErr(x.message); throw x }), undefined, true)
    if (r) { signIn(r.token, r.user); navigate('/admin') }
  }
  if (state && !state.needs_admin_setup) return <Navigate to="/admin/login" replace />
  return (
    <div className="auth-body">
      <TopNav />
      <div className="auth-wrap">
        <form className="auth-card" onSubmit={submit}>
          <div className="auth-head"><span className="portal-icon">{ROLE_META.admin.icon}</span><div><h1>Create first administrator</h1><small>One-time setup</small></div></div>
          <div className="alert info small">Enter the one-time setup code printed in the server console when MedShield started (also saved as <span className="mono">admin_setup_code.txt</span> in the data folder). This page stops working once an administrator exists.</div>
          {err && <div className="alert err" role="alert">{err}</div>}
          <Field label="Setup code"><input value={f.setup_code || ''} onChange={set('setup_code')} required autoComplete="off" /></Field>
          <Field label="Full name"><input value={f.name || ''} onChange={set('name')} required minLength={2} /></Field>
          <Field label="Email"><input type="email" value={f.email || ''} onChange={set('email')} required autoComplete="username" /></Field>
          <Field label="Password" hint="10+ characters, letters and digits"><input type="password" value={f.password || ''} onChange={set('password')} required minLength={10} autoComplete="new-password" /></Field>
          <button className="btn btn-primary btn-block" disabled={busy}>Create administrator</button>
          <div className="small"><Link to="/admin/login">Back to administrator sign in</Link></div>
        </form>
      </div>
    </div>
  )
}
