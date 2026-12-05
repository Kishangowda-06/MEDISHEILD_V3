import { useState } from 'react'
import { api, fetchBlob, openBlob, saveBlob } from '../api.js'
import { useAuth } from '../auth.jsx'
import { Field, Modal, PageTitle, Panel, Status, useAction } from '../ui.jsx'

// Download / open / explain a document. The server re-checks ownership or active consent every time.
export function DocActions({ doc, allowExplain = true }) {
  const [run, busy] = useAction()
  const [explain, setExplain] = useState(null)
  const [lang, setLang] = useState('en')
  const fetchDoc = () => fetchBlob(`/documents/${doc.id}/download`)
  const doExplain = (l) => run(async () => { setLang(l); setExplain(await api(`/documents/${doc.id}/explain?lang=${l}`)) })
  return (
    <>
      <div className="row">
        <button className="outline-btn" disabled={busy} onClick={() => run(async () => openBlob(await fetchDoc()))}>Open</button>
        <button className="outline-btn" disabled={busy} onClick={() => run(async () => saveBlob(await fetchDoc(), doc.filename || doc.title))}>Download</button>
        {allowExplain && <button className="outline-btn" disabled={busy} onClick={() => doExplain(lang)}>Explain terms</button>}
      </div>
      {explain && (
        <Modal title={`Medical terms in “${doc.title}”`} onClose={() => setExplain(null)} wide>
          <div className="stack">
            <div className="row"><span className="muted small">Explain in:</span>
              {[['en', 'English'], ['hi', 'हिन्दी'], ['kn', 'ಕನ್ನಡ']].map(([k, l]) => <button key={k} className={`chip ${lang === k ? 'on' : ''}`} onClick={() => doExplain(k)}>{l}</button>)}
            </div>
            {explain.message && <div className="alert info">{explain.message}</div>}
            {!explain.message && explain.terms.length === 0 && <div className="alert info">No known medical terms were found in this document.</div>}
            {explain.terms.map((t) => <div key={t.term} className="item"><h4 style={{ textTransform: 'capitalize' }}>{t.term}</h4><div style={{ fontSize: 13, lineHeight: 1.6 }}>{t.explanation}</div></div>)}
            {explain.disclaimer && <div className="alert warn small">{explain.disclaimer}</div>}
          </div>
        </Modal>
      )}
    </>
  )
}

export function ProfilePage() {
  const { user, refresh } = useAuth()
  const [run, busy] = useAction()
  const p = user.profile || {}
  const [f, setF] = useState({ name: user.name, phone: user.phone || '', ...p })
  const [pw, setPw] = useState({ current_password: '', new_password: '' })
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  const role = user.role
  const save = async (e) => {
    e.preventDefault()
    const body = { name: f.name, phone: f.phone }
    const keys = { patient: ['dob', 'gender', 'blood_group', 'address', 'emergency_contact'], doctor: ['experience_years', 'languages', 'bio', 'fee'], staff: ['designation'], admin: [] }[role]
    keys.forEach((k) => { if (f[k] !== undefined && f[k] !== '') body[k] = ['experience_years', 'fee'].includes(k) ? Number(f[k]) : f[k] })
    await run(async () => { await api('/auth/me', { method: 'PUT', body }); await refresh() }, 'Profile saved.')
  }
  const changePw = async (e) => {
    e.preventDefault()
    await run(async () => {
      const r = await api('/auth/password', { method: 'POST', body: pw })
      sessionStorage.setItem('medshield.token', r.token); await refresh(); setPw({ current_password: '', new_password: '' })
    }, 'Password changed.')
  }
  return (
    <>
      <PageTitle eyebrow="ACCOUNT" title="My Profile" sub="Keep your details up to date." />
      <Panel eyebrow="IDENTITY" title="Account">
        <dl className="kv">
          <dt>MedShield ID</dt><dd className="mono">{user.public_id}</dd>
          <dt>Email</dt><dd>{user.email}</dd>
          <dt>Status</dt><dd><Status s={user.status} /></dd>
          {user.reg_id && <><dt>{role === 'doctor' ? 'Licence ID' : 'Staff ID'}</dt><dd className="mono">{user.reg_id}</dd></>}
          {user.specialty && <><dt>Specialty</dt><dd>{user.specialty}</dd></>}
          {user.hospital && <><dt>{role === 'doctor' ? 'Hospital' : 'Organisation'}</dt><dd>{user.hospital}</dd></>}
        </dl>
        {role === 'patient' && <p className="small muted" style={{ marginBottom: 0 }}>Share your MedShield ID and full name with a doctor or lab so they can send you a request. They cannot see anything until you approve it.</p>}
      </Panel>
      <Panel eyebrow="PERSONAL DETAILS" title="Details">
        <form className="form" onSubmit={save}>
          <div className="two"><Field label="Full name"><input value={f.name} onChange={set('name')} required minLength={2} /></Field><Field label="Phone"><input value={f.phone} onChange={set('phone')} /></Field></div>
          {role === 'patient' && <>
            <div className="three">
              <Field label="Date of birth"><input type="date" value={f.dob || ''} onChange={set('dob')} /></Field>
              <Field label="Gender"><select value={f.gender || ''} onChange={set('gender')}><option value="">–</option><option>Female</option><option>Male</option><option>Other</option></select></Field>
              <Field label="Blood group"><select value={f.blood_group || ''} onChange={set('blood_group')}>{['', 'A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-'].map((b) => <option key={b} value={b}>{b || '–'}</option>)}</select></Field>
            </div>
            <Field label="Address"><input value={f.address || ''} onChange={set('address')} /></Field>
            <Field label="Emergency contact"><input value={f.emergency_contact || ''} onChange={set('emergency_contact')} /></Field>
          </>}
          {role === 'doctor' && <>
            <div className="three"><Field label="Experience (years)"><input type="number" min="0" value={f.experience_years ?? ''} onChange={set('experience_years')} /></Field>
              <Field label="Fee (₹)"><input type="number" min="0" value={f.fee ?? ''} onChange={set('fee')} /></Field><Field label="Languages"><input value={f.languages || ''} onChange={set('languages')} /></Field></div>
            <Field label="Bio"><textarea value={f.bio || ''} onChange={set('bio')} maxLength={600} /></Field>
          </>}
          {role === 'staff' && <Field label="Designation"><input value={f.designation || ''} onChange={set('designation')} /></Field>}
          <div><button className="btn btn-primary" disabled={busy}>Save changes</button></div>
        </form>
      </Panel>
      <Panel eyebrow="SECURITY" title="Change password">
        <form className="form" onSubmit={changePw}>
          <div className="two"><Field label="Current password"><input type="password" value={pw.current_password} onChange={(e) => setPw({ ...pw, current_password: e.target.value })} required autoComplete="current-password" /></Field>
            <Field label="New password" hint="10+ characters, letters and digits"><input type="password" value={pw.new_password} onChange={(e) => setPw({ ...pw, new_password: e.target.value })} required minLength={10} autoComplete="new-password" /></Field></div>
          <div><button className="btn btn-outline" disabled={busy}>Change password</button></div>
        </form>
      </Panel>
    </>
  )
}
