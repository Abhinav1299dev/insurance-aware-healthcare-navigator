import { useEffect, useRef } from 'react'
import L from 'leaflet'
import { CheckCircle2, CircleAlert, XCircle } from 'lucide-react'
import { CountUp } from './motion'

export function Stat({ icon: Icon, label, value, sub, tone }) {
  return (
    <div className="card stat">
      <div className="row between">
        <div className="label">{label}</div>
        {Icon && <div className="icon-tile" style={tone ? { background: `var(--${tone}-50)`, color: `var(--${tone})` } : null}><Icon size={18} /></div>}
      </div>
      <div className="value"><CountUp value={value} /></div>
      {sub && <div className="sub">{sub}</div>}
    </div>
  )
}

export function Verdict({ v }) {
  if (v === 'eligible, cashless') return <span className="chip green"><CheckCircle2 size={13} />Cashless</span>
  if (v === 'eligible, reimbursement only') return <span className="chip amber"><CircleAlert size={13} />Reimbursement</span>
  return <span className="chip red"><XCircle size={13} />Not covered</span>
}

export function Confidence({ value }) {
  if (value == null) return <span className="faint small">—</span>
  const cls = value >= 0.8 ? 'conf-high' : value >= 0.55 ? 'conf-mid' : 'conf-low'
  return (
    <div className="row" style={{ gap: 8, minWidth: 110 }}>
      <div className="bar" style={{ flex: 1 }}><i className={cls} style={{ width: `${value * 100}%` }} /></div>
      <span className="small num muted">{Math.round(value * 100)}%</span>
    </div>
  )
}

export function Empty({ icon: Icon, title, children }) {
  return (
    <div className="empty">
      {Icon && <div className="icon-tile"><Icon size={22} /></div>}
      <h3 style={{ color: 'var(--text)' }}>{title}</h3>
      <div style={{ marginTop: 6 }}>{children}</div>
    </div>
  )
}

export function Loading() {
  return <div className="empty"><div className="spinner dark" style={{ margin: '0 auto' }} /></div>
}

/** Text with [C-21] style citations turned into clickable chips. */
export function Cited({ text, onCite }) {
  const parts = (text || '').split(/(\[[A-Za-z]+-?[\w.]+\])/g)
  return (
    <p style={{ lineHeight: 1.75 }}>
      {parts.map((p, i) => {
        const m = p.match(/^\[([A-Za-z]+-?[\w.]+)\]$/)
        return m ? <button key={i} className="cite" onClick={() => onCite?.(m[1])}>{m[1]}</button> : <span key={i}>{p}</span>
      })}
    </p>
  )
}

export function HospitalMap({ origin, points, height = 340 }) {
  const ref = useRef(null)
  useEffect(() => {
    if (!ref.current || !points?.length) return
    const map = L.map(ref.current, { scrollWheelZoom: false, attributionControl: true })
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', { maxZoom: 18, attribution: '© OpenStreetMap' }).addTo(map)
    const bounds = []
    if (origin) {
      L.circleMarker(origin, { radius: 8, color: '#16203a', fillColor: '#16203a', fillOpacity: 1 }).addTo(map).bindTooltip('You')
      bounds.push(origin)
    }
    points.forEach(p => {
      const color = p.cashless ? '#1f8a5b' : '#b7791f'
      const icon = L.divIcon({ className: '', html: `<div style="background:${color};color:#fff;width:26px;height:26px;border-radius:50%;display:grid;place-items:center;font:600 12px Inter;border:2px solid #fff;box-shadow:0 1px 4px rgba(0,0,0,.3)">${p.rank}</div>`, iconSize: [26, 26], iconAnchor: [13, 13] })
      L.marker([p.lat, p.lon], { icon }).addTo(map).bindTooltip(`#${p.rank} ${p.name}`)
      bounds.push([p.lat, p.lon])
    })
    map.fitBounds(bounds, { padding: [30, 30] })
    return () => map.remove()
  }, [origin, points])
  return <div ref={ref} className="map" style={{ height }} />
}
