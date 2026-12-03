import { useEffect } from 'react'
import { Check, Minus, X } from 'lucide-react'
import { inr, pct } from '../api'
import { Verdict } from './ui'

const best = (items, f, dir = 'min') => {
  const vals = items.map(f)
  const target = dir === 'min' ? Math.min(...vals) : Math.max(...vals)
  return items.filter(x => f(x) === target).map(x => x.id)
}

/** Side-by-side comparison of up to three ranked hospitals; the best value in each row is highlighted. */
export default function Compare({ items, onClose }) {
  useEffect(() => { const k = (e) => e.key === 'Escape' && onClose(); addEventListener('keydown', k); return () => removeEventListener('keydown', k) }, [onClose])
  const rows = [
    ['Rank', x => `#${x.rank}`, best(items, x => x.rank)],
    ['Claim type', x => <Verdict v={x.verdict} />, null],
    ['You pay (estimate)', x => <b className="num">{inr(x.cost.oop)}</b>, best(items, x => x.cost.oop)],
    ['Insurer pays', x => <span className="num">{inr(x.cost.claim)}</span>, best(items, x => x.cost.claim, 'max')],
    ['Hospital bill', x => <span className="num">{inr(x.cost.bill)}</span>, best(items, x => x.cost.bill)],
    ['Share covered', x => pct(x.cost.claim / x.cost.bill), best(items, x => x.cost.claim / x.cost.bill, 'max')],
    ['Room per day', x => <>{inr(x.room_rent)} {x.room_rent > x.room_limit ? <span className="chip amber">over limit</span> : <span className="chip green">within limit</span>}</>, best(items, x => x.room_rent)],
    ['Room-rent deduction', x => (x.cost.proration_factor < 1 ? `Pays ${pct(x.cost.proration_factor)} of room-linked charges` : 'None'), best(items, x => -x.cost.proration_factor)],
    ['Distance', x => `${x.distance_km} km`, best(items, x => x.distance_km)],
    ['Patient rating', x => x.rating.toFixed(1), best(items, x => x.rating, 'max')],
    ['NABH accredited', x => (x.nabh ? <Check size={16} color="var(--green)" /> : <Minus size={16} />), null],
    ['Within your budget', x => (x.within_budget ? <Check size={16} color="var(--green)" /> : <Minus size={16} />), null],
    ['Ranking score', x => x.score.toFixed(3), best(items, x => x.score, 'max')],
  ]
  return (
    <div className="modal" onClick={onClose}>
      <div className="card compare" onClick={e => e.stopPropagation()}>
        <div className="card-head"><div><h2>Compare hospitals</h2><div className="muted small">Best value in each row is highlighted.</div></div>
          <button className="btn ghost sm" onClick={onClose} aria-label="Close"><X size={17} /></button></div>
        <div style={{ overflowX: 'auto' }}>
          <table className="table compare-table">
            <thead><tr><th />{items.map(x => <th key={x.id}><div style={{ color: 'var(--text)', fontSize: 14 }}>{x.name}</div><div className="faint">{x.area}</div></th>)}</tr></thead>
            <tbody>{rows.map(([label, f, winners]) => (
              <tr key={label}><td className="muted">{label}</td>
                {items.map(x => <td key={x.id} className={winners && items.length > 1 && winners.length < items.length && winners.includes(x.id) ? 'win' : ''}>{f(x)}</td>)}</tr>
            ))}</tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
