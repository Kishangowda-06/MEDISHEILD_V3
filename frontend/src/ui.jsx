import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react'

export const fmt = (iso) => (iso ? new Date(iso).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' }) : '–')
export const fmtDate = (d) => (d ? new Date(d + 'T00:00:00').toLocaleDateString([], { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric' }) : '–')
export const bytes = (n) => (n > 1048576 ? (n / 1048576).toFixed(1) + ' MB' : Math.max(1, Math.round(n / 1024)) + ' KB')
export const DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
export const todayStr = () => { const d = new Date(); d.setMinutes(d.getMinutes() - d.getTimezoneOffset()); return d.toISOString().slice(0, 10) }
export const firstName = (n) => (n || '').replace(/^(dr\.?|mr\.?|ms\.?|mrs\.?)\s+/i, '').split(' ')[0]

/* ---------- toasts ---------- */
const ToastCtx = createContext(() => {})
export const useToast = () => useContext(ToastCtx)
export function ToastProvider({ children }) {
  const [items, setItems] = useState([])
  const push = useCallback((msg, kind = 'ok') => {
    const id = Math.random()
    setItems((x) => [...x, { id, msg, kind }])
    setTimeout(() => setItems((x) => x.filter((i) => i.id !== id)), kind === 'err' ? 7000 : 3500)
  }, [])
  return (
    <ToastCtx.Provider value={push}>
      {children}
      <div className="toast-stack" role="status" aria-live="polite">{items.map((t) => <div key={t.id} className={`toast-item ${t.kind}`}>{t.msg}</div>)}</div>
    </ToastCtx.Provider>
  )
}

// Run an async action with a busy flag and an error toast (pass quiet=true when the form shows the error itself).
export function useAction() {
  const toast = useToast()
  const [busy, setBusy] = useState(false)
  const run = async (fn, okMsg, quiet = false) => {
    setBusy(true)
    try { const r = await fn(); if (okMsg) toast(okMsg); return r }
    catch (e) { if (!quiet) toast(e.message, 'err') }
    finally { setBusy(false) }
  }
  return [run, busy]
}

export function useLoad(fn, deps = []) {
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const fnRef = useRef(fn); fnRef.current = fn
  const reload = useCallback(async () => {
    setLoading(true)
    try { setData(await fnRef.current()); setError('') } catch (e) { setError(e.message) }
    setLoading(false)
  }, [])
  useEffect(() => { reload() }, deps) // eslint-disable-line
  return { data, error, loading, reload, setData }
}

/* ---------- design components ---------- */
export const Panel = ({ eyebrow, title, action, children, className = '' }) => (
  <article className={`panel ${className}`}>
    {(title || action) && (
      <div className="panel-heading">
        <div>{eyebrow && <span className="eyebrow">{eyebrow}</span>}<h2>{title}</h2></div>
        {action}
      </div>
    )}
    {children}
  </article>
)
export const Banner = ({ eyebrow = 'MEDISHIELD OVERVIEW', title, sub, symbol = '✚' }) => (
  <section className="welcome-banner"><div><span className="eyebrow">{eyebrow}</span><h1>{title}</h1><p>{sub}</p></div><div className="banner-symbol" aria-hidden>{symbol}</div></section>
)
export const PageTitle = ({ eyebrow, title, sub, action }) => (
  <div className="page-title row between" style={{ alignItems: 'flex-end' }}>
    <div>{eyebrow && <span className="eyebrow">{eyebrow}</span>}<h1>{title}</h1>{sub && <p>{sub}</p>}</div>
    {action}
  </div>
)
export const Stat = ({ icon, color = 'blue', label, value, foot = 'Live data' }) => (
  <article className="stat-card"><div className="stat-top"><span className={`stat-icon ${color}`} aria-hidden>{icon}</span><span className="stat-label">{label}</span></div><strong>{value}</strong><span className="stat-foot">{foot}</span></article>
)
export const Field = ({ label, hint, children }) => (
  <label className="field"><span>{label}</span>{children}{hint && <small>{hint}</small>}</label>
)
const KIND = { active: 'success', approved: 'success', confirmed: 'success', verified: 'success', success: 'success', reviewed: 'muted',
  completed: 'info', pending: 'warning', booked: 'warning', medium: 'warning',
  rejected: 'danger', declined: 'danger', revoked: 'danger', suspended: 'danger', high: 'danger', open: 'danger', denied: 'danger',
  cancelled: 'muted', expired: 'muted', low: 'info' }
export const Status = ({ s, kind }) => <span className={`status ${kind || KIND[s] || 'muted'}`} style={{ textTransform: 'capitalize' }}>{s}</span>
export const Empty = ({ children }) => <div className="empty">{children}</div>
export const Loading = ({ error, loading, children }) => error ? <div className="alert err">{error}</div> : loading ? <div className="loadingline">Loading…</div> : children
export function Modal({ title, onClose, children, wide }) {
  useEffect(() => {
    const h = (e) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', h); return () => window.removeEventListener('keydown', h)
  }, [onClose])
  return (
    <div className="modal-backdrop open" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className={`modal ${wide ? 'wide' : ''}`} role="dialog" aria-modal="true" aria-label={title}>
        <button className="modal-close" onClick={onClose} aria-label="Close">×</button>
        <span className="eyebrow">MEDISHIELD</span>
        <h2>{title}</h2>
        <div className="modal-body">{children}</div>
      </div>
    </div>
  )
}
export function Tabs({ tabs, value, onChange }) {
  return <div className="tabs">{tabs.map(([k, l]) => <button key={k} className={value === k ? 'on' : ''} onClick={() => onChange(k)}>{l}</button>)}</div>
}
export const BrandMark = ({ size = 39 }) => <span className="brand-mark" style={{ width: size, height: size, fontSize: size * 0.64 }} aria-hidden>✚</span>
