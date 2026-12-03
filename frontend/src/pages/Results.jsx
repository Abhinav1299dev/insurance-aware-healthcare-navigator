import { useEffect, useMemo, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft, BadgeCheck, Ban, Building2, ClipboardList, Columns3, Info, Lightbulb, MapPin, Star, Wallet, X } from 'lucide-react'
import { api, fmtDate, inr, pct } from '../api'
import { Empty, HospitalMap, Loading, Stat, Verdict } from '../components/ui'
import Explain from '../components/Explain'
import Guide from '../components/Guide'
import Compare from '../components/Compare'

const AREAS = {
  Kothrud: [18.5074, 73.8077], Baner: [18.559, 73.7868], Aundh: [18.558, 73.8075], Shivajinagar: [18.5308, 73.8475],
  Camp: [18.5135, 73.877], Hadapsar: [18.5089, 73.926], 'Viman Nagar': [18.5679, 73.9143], Kharadi: [18.5515, 73.9348],
  Wakad: [18.5987, 73.765], Hinjewadi: [18.5913, 73.7389], Swargate: [18.5018, 73.8636], Pimpri: [18.6298, 73.7997],
  Katraj: [18.4575, 73.8677], Deccan: [18.5167, 73.8411],
}

export default function Results() {
  const { id } = useParams()
  const [r, setR] = useState(null)
  const [err, setErr] = useState('')
  const [sort, setSort] = useState('rank')
  const [open, setOpen] = useState(null)
  const [view, setView] = useState('list')
  const [picked, setPicked] = useState([])
  const [comparing, setComparing] = useState(false)
  const pick = (hid) => setPicked(p => (p.includes(hid) ? p.filter(x => x !== hid) : p.length >= 3 ? p : [...p, hid]))
  useEffect(() => { api(`/api/recommendations/${id}`).then(setR).catch(e => setErr(e.message)) }, [id])
  const rows = useMemo(() => {
    if (!r) return []
    const xs = [...r.results]
    if (sort === 'oop') xs.sort((a, b) => a.cost.oop - b.cost.oop)
    if (sort === 'distance') xs.sort((a, b) => a.distance_km - b.distance_km)
    return xs
  }, [r, sort])
  const origin = useMemo(() => (r ? AREAS[r.request.area] : null), [r])
  if (err) return <Empty title="Could not load results">{err}</Empty>
  if (!r) return <Loading />
  const best = r.results[0]
  const cheapest = r.results.length ? r.results.reduce((a, b) => (a.cost.oop <= b.cost.oop ? a : b)) : null
  const req = r.request

  return (
    <div className="stack gap16">
      <Link to="/find" className="row small" style={{ gap: 6 }}><ArrowLeft size={15} />New search</Link>
      <Guide page="results" />
      <div className="page-head">
        <div>
          <h1>{r.procedure_label}</h1>
          <p>{r.policy.name} · admission {fmtDate(req.admission)} · age {req.age} · near {req.area} · {r.results[0]?.room_label || req.room_category} room</p>
        </div>
        <div className="row small muted"><span className="chip gray">Ranker: {r.ranker === 'lightgbm' ? 'LightGBM LambdaRank' : 'linear'}</span><span className="chip gray">Retrieval: BM25 + {r.retrieval.toUpperCase()}</span></div>
      </div>

      {r.changed_since && (
        <div className="banner warn"><Info size={20} style={{ flex: 'none' }} />
          <div>These are the results as first shown. Running the same search today would give a different
            answer (the policy, hospitals or ranking model have changed since). <Link to="/find">Run a new search</Link>.</div>
        </div>
      )}

      {r.summary?.status === 'not_covered' && (
        <div className="banner danger"><Ban size={20} style={{ flex: 'none' }} />
          <div><b>Not covered by this policy right now.</b> <span>{r.summary.reason}</span>{r.summary.clause && <> (clause <span className="cite">{r.summary.clause}</span>)</>}.
            <div className="small" style={{ marginTop: 4 }}>No hospital can be recommended for a cashless or reimbursed claim. Check the date when the waiting period ends, or ask the insurer about exceptions.</div></div></div>
      )}

      {best && (
        <div className="grid g4">
          <Stat icon={BadgeCheck} label="Top recommendation" value={<span style={{ fontSize: 17 }}>{best.name}</span>} sub={`${best.area} · ${best.distance_km} km`} tone="green" />
          <Stat icon={Wallet} label="You pay at top pick" value={inr(best.cost.oop)} sub={`Insurer pays ${inr(best.cost.claim)}`} />
          <Stat icon={Wallet} label="Lowest out-of-pocket" value={inr(cheapest.cost.oop)} sub={cheapest.name} tone="amber" />
          <Stat icon={Building2} label="Eligible hospitals" value={r.results.length} sub={`${r.results.filter(x => x.cashless).length} cashless · ${r.excluded.length} filtered out`} />
        </div>
      )}

      {best && (
        <div className="card">
          <div className="card-head">
            <h2>Ranked hospitals</h2>
            <div className="row">
              <div className="seg">{[['list', 'List'], ['map', 'Map']].map(([k, l]) => <button key={k} className={view === k ? 'on' : ''} onClick={() => setView(k)}>{l}</button>)}</div>
              <select className="input" style={{ height: 34, width: 190 }} value={sort} onChange={e => setSort(e.target.value)}>
                <option value="rank">Sort: recommended</option><option value="oop">Sort: lowest you pay</option><option value="distance">Sort: nearest</option></select>
            </div>
          </div>
          {view === 'map' && <div className="card-body"><HospitalMap origin={origin} points={r.results} height={420} />
            <div className="row small muted" style={{ marginTop: 10 }}><span className="chip green">● Cashless</span><span className="chip amber">● Reimbursement</span><span>Dark dot: your location</span></div></div>}
          {view === 'list' && rows.map(h => (
            <div key={h.id} className="result">
              <div className={`rank ${h.rank === 1 ? 'top' : ''}`}>{h.rank}</div>
              <div className="stack gap8">
                <div className="row wrap"><h3><Link to={`/hospitals/${h.id}`} className="hlink">{h.name}</Link></h3><Verdict v={h.verdict} />{h.nabh && <span className="chip blue">NABH</span>}{!h.within_budget && <span className="chip amber">Over budget</span>}</div>
                <div className="row wrap small muted" style={{ gap: 14 }}>
                  <span className="row" style={{ gap: 4 }}><MapPin size={14} />{h.area} · {h.distance_km} km</span>
                  <span className="row" style={{ gap: 4 }}><Star size={14} />{h.rating.toFixed(1)}</span>
                  <span>{h.room_label} {inr(h.room_rent)}/day {h.room_rent > h.room_limit ? <span style={{ color: 'var(--amber)' }}>(limit {inr(h.room_limit)})</span> : <span style={{ color: 'var(--green)' }}>(within limit)</span>}</span>
                  <span>Score {h.score.toFixed(3)}</span>
                </div>
                <p className="small" style={{ color: '#3a4459', maxWidth: 760 }}>{h.explanation.replace(/\s?\[[^\]]+\]/g, '').split(/(?<=\.)\s/).filter(s => /caps|co-payment|deductible|paid at|reimbursement|scores well|holds it back/.test(s)).slice(0, 3).join(' ')}</p>
                <RoomTip h={h} />
                <div className="row wrap" style={{ gap: 8 }}>
                  <button className="btn secondary sm" onClick={() => setOpen(h.id)}><Info size={14} />Why this hospital?</button>
                  <Link className="btn secondary sm" to={`/results/${r.id}/plan/${h.id}`}><ClipboardList size={14} />Admission plan</Link>
                  <label className={`check compare-pick ${picked.includes(h.id) ? 'on' : ''}`}><input type="checkbox" checked={picked.includes(h.id)} disabled={!picked.includes(h.id) && picked.length >= 3} onChange={() => pick(h.id)} />Compare</label>
                </div>
              </div>
              <div className="oop">
                <div className="muted small">You pay (est.)</div>
                <div className="amt">{inr(h.cost.oop)}</div>
                <div className="small muted">of {inr(h.cost.bill)} bill</div>
                <div className="bar" style={{ marginTop: 8 }}><i style={{ width: `${(h.cost.claim / h.cost.bill) * 100}%`, background: 'var(--green)' }} /></div>
                <div className="small faint" style={{ marginTop: 4 }}>Insurer covers {pct(h.cost.claim / h.cost.bill)}</div>
              </div>
            </div>
          ))}
        </div>
      )}

      {r.excluded.length > 0 && (
        <div className="card">
          <div className="card-head"><h2>Filtered out</h2><span className="muted small">{r.excluded.length} hospitals</span></div>
          <table className="table"><tbody>{r.excluded.map(e => (
            <tr key={e.id}><td style={{ fontWeight: 500 }}>{e.name}</td><td className="muted">{e.reason}{e.clause && <> <span className="cite">{e.clause}</span></>}</td></tr>))}</tbody></table>
        </div>
      )}
      {picked.length > 0 && (
        <div className="compare-bar">
          <span><b>{picked.length}</b> of 3 selected</span>
          <span className="muted small">{r.results.filter(x => picked.includes(x.id)).map(x => x.name).join(' · ')}</span>
          <button className="btn sm" disabled={picked.length < 2} onClick={() => setComparing(true)}><Columns3 size={14} />Compare</button>
          <button className="btn ghost sm" onClick={() => setPicked([])} aria-label="Clear selection"><X size={15} /></button>
        </div>
      )}
      {comparing && <Compare items={r.results.filter(x => picked.includes(x.id))} onClose={() => setComparing(false)} />}
      {open && <Explain rid={r.id} hid={open} onClose={() => setOpen(null)} />}
    </div>
  )
}

function RoomTip({ h }) {
  const best = (h.room_options || []).filter(o => o.oop < h.cost.oop - 0.5).sort((a, b) => a.oop - b.oop)[0]
  if (!best) return null
  return (
    <div className="room-tip small"><Lightbulb size={14} />
      A {best.label.toLowerCase()} room ({inr(best.rent)}/day) would cut your share to {inr(best.oop)}: you save <b>{inr(h.cost.oop - best.oop)}</b>.
    </div>
  )
}
