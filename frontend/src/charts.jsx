// Small real-data versions of the design's "Activity overview" chart, health ring and "Recent activity" timeline.
const localKey = (d) => { const x = new Date(d); x.setMinutes(x.getMinutes() - x.getTimezoneOffset()); return x.toISOString().slice(0, 10) }
const keyOf = (v) => (typeof v === 'string' && v.length === 10 ? v : localKey(v))

export function ActivityChart({ events = [], mode = 'past', label = 'events' }) {
  const today = new Date(); today.setHours(12, 0, 0, 0)
  const days = Array.from({ length: 7 }, (_, i) => { const d = new Date(today); d.setDate(d.getDate() + (mode === 'past' ? i - 6 : i)); return d })
  const keys = days.map(localKey)
  const counts = keys.map((k) => events.filter((e) => keyOf(e) === k).length)
  const max = Math.max(4, ...counts)
  const top = Math.ceil(max / 4) * 4
  const W = 600, H = 170
  const pts = counts.map((c, i) => [(i / 6) * W, H - (c / top) * (H - 14) - 4])
  const line = pts.map((p, i) => `${i ? 'L' : 'M'}${p[0].toFixed(1)} ${p[1].toFixed(1)}`).join(' ')
  const total = counts.reduce((a, b) => a + b, 0)
  return (
    <div>
      <div className="chart-area" role="img" aria-label={`${total} ${label} over the ${mode === 'past' ? 'last' : 'next'} 7 days`}>
        <div className="chart-y">{[top, top * 0.75, top * 0.5, top * 0.25, 0].map((v, i) => <span key={i}>{Math.round(v)}</span>)}</div>
        <div className="chart">
          <div className="chart-gridlines" />
          <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none">
            <path d={`${line} L${W} ${H} L0 ${H}Z`} fill="#1689e820" />
            <path d={line} fill="none" stroke="#1689e8" strokeWidth="3" vectorEffect="non-scaling-stroke" />
            {pts.map((p, i) => counts[i] > 0 && <circle key={i} cx={p[0]} cy={p[1]} r="4" fill="#fff" stroke="#1689e8" strokeWidth="2" vectorEffect="non-scaling-stroke" />)}
          </svg>
          <div className="chart-x">{days.map((d, i) => <span key={i}>{d.toLocaleDateString([], { weekday: 'short' })}</span>)}</div>
        </div>
      </div>
      <div className="small muted" style={{ marginTop: 8 }}>{total} {label} in the {mode === 'past' ? 'last' : 'next'} 7 days</div>
    </div>
  )
}

export function Ring({ percent, title, sub }) {
  const p = percent == null ? 0 : Math.max(0, Math.min(100, Math.round(percent)))
  return (
    <div className="overview-visual">
      <div className="ring" style={{ background: `conic-gradient(#1689e8 0 ${p}%, #dfeefa ${p}% 100%)` }}><span>{percent == null ? '–' : `${p}%`}</span></div>
      <div><b>{title}</b><small>{sub}</small></div>
    </div>
  )
}

export function Timeline({ items = [], empty = 'No activity yet.' }) {
  if (items.length === 0) return <div className="small muted">{empty}</div>
  return <div className="timeline">{items.map((it, i) => <div key={i}><i className="timeline-dot" /><b>{it.title}</b><small>{it.sub}</small></div>)}</div>
}
