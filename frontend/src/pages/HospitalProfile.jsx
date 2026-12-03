import { useEffect, useMemo, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { ArrowLeft, BadgeCheck, BedDouble, Check, Minus, Phone, Search, ShieldCheck, Star, Stethoscope } from 'lucide-react'
import { api, inr } from '../api'
import { Empty, HospitalMap, Loading, Stat } from '../components/ui'
import Guide from '../components/Guide'
import { useApp } from '../context'

export default function HospitalProfile() {
  const { id } = useParams()
  const nav = useNavigate()
  const { user } = useApp()
  const [h, setH] = useState(null)
  const [err, setErr] = useState('')
  const [policy, setPolicy] = useState(null)
  useEffect(() => { api(`/api/hospitals/${id}`).then(setH).catch(e => setErr(e.message)) }, [id])
  useEffect(() => { api('/api/policies').then(ps => setPolicy(ps.find(p => p.status === 'processed') || null)).catch(() => {}) }, [])
  const points = useMemo(() => (h ? [{ ...h, rank: '+', cashless: (h.networks || []).length > 0 }] : []), [h])
  if (err) return <Empty title="Hospital not found">{err}</Empty>
  if (!h) return <Loading />

  const cov = policy?.coverage || {}
  const limit = cov.room_rent_pct ? cov.sum_insured * cov.room_rent_pct : cov.room_rent_cap || null
  const insurerMatch = (n) => policy?.insurer && n.toLowerCase().split(' ')[0] === policy.insurer.toLowerCase().split(' ')[0]
  const cashlessForMe = policy && h.networks.some(insurerMatch)

  return (
    <div className="stack gap16">
      <Link to="/hospitals" className="row small" style={{ gap: 6 }}><ArrowLeft size={15} />All hospitals</Link>
      <Guide page="hospital" />

      <div className="card hosp-hero">
        <div className="hosp-avatar"><Stethoscope size={26} /></div>
        <div style={{ flex: 1, minWidth: 0 }}>
          <div className="row wrap" style={{ gap: 8 }}>
            <h1>{h.name}</h1>
            {h.nabh && <span className="chip blue"><BadgeCheck size={13} />NABH accredited</span>}
            {policy && (cashlessForMe ? <span className="chip green">Cashless with your policy</span> : <span className="chip amber">Reimbursement with your policy</span>)}
          </div>
          <div className="row wrap muted" style={{ gap: 16, marginTop: 6 }}>
            <span>{h.address}</span>
            <span className="row" style={{ gap: 4 }}><Star size={14} color="var(--amber)" />{h.rating.toFixed(1)} patient rating</span>
            <span className="row" style={{ gap: 4 }}><Phone size={14} />{h.phone}</span>
          </div>
        </div>
        {user.role === 'patient' && <button className="btn" onClick={() => nav('/find')}><Search size={15} />Estimate my cost here</button>}
      </div>

      <div className="grid g4">
        <Stat icon={BedDouble} label="Beds" value={h.beds} sub={h.icu_beds ? `${h.icu_beds} ICU beds` : 'No ICU'} />
        <Stat icon={Stethoscope} label="Departments" value={h.departments.length} sub={h.departments[0]?.label} />
        <Stat icon={ShieldCheck} label="Insurer tie-ups" value={h.networks.length} sub="Cashless networks" tone="green" />
        <Stat icon={BadgeCheck} label="Procedures priced" value={h.packages.length} sub={`From ${inr(h.packages[0]?.package)}`} tone="amber" />
      </div>

      <div className="split">
        <div className="stack gap16">
          <div className="card">
            <div className="card-head"><h2>Room tariffs</h2>{limit && <span className="small muted">Your policy limit: {inr(limit)} / day</span>}</div>
            <table className="table">
              <thead><tr><th>Room</th><th style={{ textAlign: 'right' }}>Per day</th>{limit && <th>Against your limit</th>}</tr></thead>
              <tbody>{h.rooms.map(r => (
                <tr key={r.category}>
                  <td style={{ fontWeight: 600 }}>{r.label}</td>
                  <td className="num" style={{ textAlign: 'right' }}>{inr(r.rent)}</td>
                  {limit && <td>{r.rent <= limit
                    ? <span className="chip green">Within limit</span>
                    : <span className="chip amber">Over by {inr(r.rent - limit)}: room-linked charges paid at {Math.round((limit / r.rent) * 100)}%</span>}</td>}
                </tr>))}</tbody>
            </table>
          </div>

          <div className="card">
            <div className="card-head"><h2>Procedure packages</h2><span className="small muted">Typical all-inclusive estimate</span></div>
            <table className="table">
              <thead><tr><th>Procedure</th><th>Typical stay</th><th style={{ textAlign: 'right' }}>Package</th></tr></thead>
              <tbody>{h.packages.map(p => (
                <tr key={p.procedure}>
                  <td style={{ fontWeight: 500 }}>{p.label}</td>
                  <td className="muted">{p.days} day{p.days > 1 ? 's' : ''}</td>
                  <td className="num" style={{ textAlign: 'right', fontWeight: 600 }}>{inr(p.package)}</td>
                </tr>))}</tbody>
            </table>
          </div>
        </div>

        <div className="stack gap16">
          <HospitalMap points={points} height={220} />
          <div className="card">
            <div className="card-head"><h3>Departments</h3><span className="small muted">Case volume</span></div>
            <div className="card-body stack gap8">
              {h.departments.map(d => (
                <div key={d.id}>
                  <div className="row between small"><span style={{ fontWeight: 500 }}>{d.label}</span><span className="muted">{d.volume >= 0.7 ? 'High' : d.volume >= 0.5 ? 'Medium' : 'Low'}</span></div>
                  <div className="bar" style={{ marginTop: 4, height: 6 }}><i style={{ width: `${d.volume * 100}%` }} /></div>
                </div>))}
            </div>
          </div>
          <div className="card">
            <div className="card-head"><h3>Cashless insurers</h3></div>
            <div className="card-body row wrap gap4">
              {h.networks.length ? h.networks.map(n => <span key={n} className={`chip ${insurerMatch(n) ? 'green' : 'gray'}`}>{n}</span>) : <span className="faint small">No cashless tie-ups: claims are by reimbursement.</span>}
            </div>
          </div>
          <div className="card">
            <div className="card-head"><h3>Facilities</h3></div>
            <div className="card-body facilities">
              {h.facilities.map(f => (
                <div key={f.name} className={f.available ? '' : 'off'}>
                  {f.available ? <Check size={14} color="var(--green)" /> : <Minus size={14} />}{f.name}
                </div>))}
            </div>
          </div>
        </div>
      </div>
      <div className="faint small">Fictional demo hospital. Tariffs and facilities are illustrative.</div>
    </div>
  )
}
