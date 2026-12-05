import { useEffect, useRef, useState } from 'react'
import { api } from './api.js'

const T = {
  en: { title: 'AI Healthcare Companion', ph: 'Ask about a medical term or MedShield…', send: 'Send', note: 'General information only – not medical advice.' },
  hi: { title: 'AI हेल्थकेयर साथी', ph: 'चिकित्सा शब्द या MedShield के बारे में पूछें…', send: 'भेजें', note: 'केवल सामान्य जानकारी – चिकित्सा सलाह नहीं।' },
  kn: { title: 'AI ಆರೋಗ್ಯ ಸಹಾಯಕ', ph: 'ವೈದ್ಯಕೀಯ ಪದ ಅಥವಾ MedShield ಬಗ್ಗೆ ಕೇಳಿ…', send: 'ಕಳುಹಿಸಿ', note: 'ಸಾಮಾನ್ಯ ಮಾಹಿತಿ ಮಾತ್ರ – ವೈದ್ಯಕೀಯ ಸಲಹೆ ಅಲ್ಲ.' },
}
export const openCompanion = () => window.dispatchEvent(new Event('medshield:open-companion'))

export default function Companion({ launcher = true }) {
  const [open, setOpen] = useState(false)
  const [lang, setLang] = useState(() => { try { return localStorage.getItem('medshield.lang') || 'en' } catch { return 'en' } })
  const [msgs, setMsgs] = useState([])
  const [sugg, setSugg] = useState([])
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const log = useRef(null)

  const ask = async (message, l = lang, silent = false) => {
    if (!silent) setMsgs((m) => [...m, { me: true, t: message }])
    setBusy(true)
    try {
      const r = await api('/companion/chat', { method: 'POST', body: { message, lang: l }, auth: false })
      setMsgs((m) => [...m, { t: r.reply }]); setSugg(r.suggestions || [])
    } catch (e) { setMsgs((m) => [...m, { t: e.message }]) }
    setBusy(false)
  }
  useEffect(() => { const h = () => setOpen(true); window.addEventListener('medshield:open-companion', h); return () => window.removeEventListener('medshield:open-companion', h) }, [])
  useEffect(() => { if (open && msgs.length === 0) ask('', lang, true) }, [open]) // eslint-disable-line
  useEffect(() => { log.current && (log.current.scrollTop = log.current.scrollHeight) }, [msgs, busy])
  const changeLang = (l) => { setLang(l); try { localStorage.setItem('medshield.lang', l) } catch {} ; setMsgs([]); setTimeout(() => ask('', l, true), 0) }
  const submit = (e) => { e.preventDefault(); const v = text.trim(); if (!v || busy) return; setText(''); ask(v) }

  if (!open) return launcher ? <button className="cmp-btn" onClick={() => setOpen(true)} aria-label="Open healthcare companion" title={T[lang].title}>✧</button> : null
  return (
    <div className="cmp" role="dialog" aria-label={T[lang].title}>
      <header>
        <span>✧ {T[lang].title}</span>
        <span className="row" style={{ gap: 6 }}>
          <select value={lang} onChange={(e) => changeLang(e.target.value)} aria-label="Language">
            <option value="en">English</option><option value="hi">हिन्दी</option><option value="kn">ಕನ್ನಡ</option>
          </select>
          <button className="x" onClick={() => setOpen(false)} aria-label="Close">✕</button>
        </span>
      </header>
      <div className="log" ref={log}>
        {msgs.map((m, i) => <div key={i} className={`msg ${m.me ? 'me' : 'bot'}`}>{m.t}</div>)}
        {busy && <div className="msg bot">…</div>}
      </div>
      <div className="sugg">{sugg.map((s) => <button key={s} onClick={() => ask(s)}>{s}</button>)}</div>
      <form onSubmit={submit}>
        <input value={text} onChange={(e) => setText(e.target.value)} placeholder={T[lang].ph} maxLength={500} aria-label="Message" />
        <button className="btn btn-primary btn-sm" disabled={busy || !text.trim()}>{T[lang].send}</button>
      </form>
      <div className="note">{T[lang].note}</div>
    </div>
  )
}
