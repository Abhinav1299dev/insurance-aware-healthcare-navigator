import { useCallback, useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { FileCheck2, Search } from 'lucide-react'
import { api, fmtDate, fmtTime, inr } from '../api'
import { useApp } from '../context'
import { Empty, Loading } from '../components/ui'
import Guide from '../components/Guide'
import { ClaimStatus, SlaClock } from '../components/roles'

const HEAD = {
  patient: ['My claims', 'Cashless claims you have started. Track each one live.'],
  staff: ['Insurance desk', 'Cashless claims for your hospital: check documents, send pre-authorisations, submit final bills.'],
  insurer: ['Claims queue', 'Pre-authorisations and final bills waiting for a decision, oldest first, with the IRDAI clock.'],
  admin: ['All claims', 'Every claim across hospitals and insurers.'],
}
// The tab each role cares about first: what is waiting for them.
const MINE = { patient: ['open'], staff: ['intimated', 'query', 'approved'], insurer: ['preauth_submitted', 'final_submitted'], admin: ['open'] }
const TABS = [['mine', 'Needs action'], ['open', 'Open'], ['all', 'All'], ['done', 'Closed']]

export function useClaims() {
  const [list, setList] = useState(null)
  const load = useCallback(() => api('/api/claims').then(setList).catch(() => setList([])), [])
  useEffect(() => { load(); const t = setInterval(() => { if (!document.hidden) load() }, 15000); return () => clearInterval(t) }, [load])
  return list
}

export function ClaimTable({ rows, empty }) {
  const nav = useNavigate()
  if (!rows.length) return <Empty icon={FileCheck2} title="Nothing here">{empty}</Empty>
  return (
    <div className="table-wrap"><table className="table">
      <thead><tr><th>Claim</th><th>Treatment and hospital</th><th>Admission</th><th>Status</th><th>IRDAI clock / updated</th><th style={{ textAlign: 'right' }}>Amount</th></tr></thead>
      <tbody>{rows.map(c => (
        <tr key={c.id} className="click" onClick={() => nav(`/claims/${c.id}`)}>
          <td className="mono small nowrap">{c.number}</td>
          <td><div style={{ fontWeight: 600 }}>{c.procedure_label}</div><div className="small muted">{c.hospital_name}</div></td>
          <td className="muted">{fmtDate(c.admission)}</td>
          <td><ClaimStatus status={c.status} label={c.status_label} /></td>
          <td>{c.sla_running ? <SlaClock sla={c.sla_running} compact /> : <span className="small faint">{fmtTime(c.updated_at)}</span>}</td>
          <td className="num" style={{ textAlign: 'right', fontWeight: 600 }}>{inr(c.settled_amount ?? c.approved_amount ?? c.estimate_claim)}</td>
        </tr>))}</tbody>
    </table></div>
  )
}

export default function Claims() {
  const { user } = useApp()
  const list = useClaims()
  const [tab, setTab] = useState('mine')
  const [q, setQ] = useState('')
  const rows = useMemo(() => {
    if (!list) return []
    const want = MINE[user.role] || ['open']
    const open = (c) => !['settled', 'rejected', 'cancelled'].includes(c.status)
    let xs = list.filter(c => tab === 'all' || (tab === 'open' && open(c)) || (tab === 'done' && !open(c)) || (tab === 'mine' && (want.includes('open') ? open(c) : want.includes(c.status))))
    if (q) xs = xs.filter(c => `${c.number} ${c.hospital_name} ${c.procedure_label}`.toLowerCase().includes(q.toLowerCase()))
    if (user.role === 'insurer' && tab === 'mine') xs = [...xs].sort((a, b) => new Date(a.sla_running?.started || a.updated_at) - new Date(b.sla_running?.started || b.updated_at))
    return xs
  }, [list, tab, q, user.role])
  const [title, sub] = HEAD[user.role] || HEAD.patient
  if (!list) return <Loading />
  const count = (t) => list.filter(c => (t === 'mine' ? (MINE[user.role].includes('open') ? !['settled', 'rejected', 'cancelled'].includes(c.status) : MINE[user.role].includes(c.status)) : true)).length

  return (
    <div className="stack gap16">
      <Guide page="claims" />
      <div className="page-head"><div><h1>{title}</h1><p>{sub}</p></div></div>
      <div className="card">
        <div className="card-head">
          <div className="seg">{TABS.map(([k, l]) => <button key={k} className={tab === k ? 'on' : ''} onClick={() => setTab(k)}>{l}{k === 'mine' && <span className="count">{count('mine')}</span>}</button>)}</div>
          <div className="claim-search"><Search size={15} style={{ position: 'absolute', left: 12, top: 12, color: 'var(--faint)' }} />
            <input className="input" style={{ paddingLeft: 34 }} placeholder="Claim number, hospital, treatment" value={q} onChange={e => setQ(e.target.value)} /></div>
        </div>
        <ClaimTable rows={rows} role={user.role} empty={user.role === 'patient' ? 'Start a cashless claim from a hospital’s admission plan.' : 'No claims are waiting for you.'} />
      </div>
    </div>
  )
}
