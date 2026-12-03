import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { Activity, BadgeIndianRupee, Building2, ClipboardList, FileCheck2, Gauge, Hourglass, Inbox, Search, ShieldCheck, Timer, Users } from 'lucide-react'
import { api, inr } from '../api'
import { useApp } from '../context'
import { Loading, Stat } from '../components/ui'
import Guide from '../components/Guide'
import { RoleCard } from '../components/roles'
import { ClaimTable, useClaims } from './Claims'

// Decision time: seconds under a minute (a fast demo decision), else minutes.
const mins = (m) => (m == null ? '—' : m < 1 ? `${Math.max(1, Math.round(m * 60))} s` : `${m} min`)
const open = (c) => !['settled', 'rejected', 'cancelled'].includes(c.status)

function useStats() {
  const [s, setS] = useState(null)
  const list = useClaims()
  useEffect(() => { api('/api/claims/stats').then(setS).catch(() => setS({})) }, [list])
  return [s, list]
}

/** The same KPIs split by counterparty: insurers for a hospital desk, hospitals for an insurer. */
function Breakdown({ rows, title, who }) {
  if (!rows?.length) return null
  return (
    <div className="card">
      <div className="card-head"><div><h2>{title}</h2><div className="muted small">Claims, decision speed and money, per {who}</div></div></div>
      <div className="table-wrap"><table className="table">
        <thead><tr><th>{who[0].toUpperCase() + who.slice(1)}</th><th className="num">Claims</th><th className="num">Open</th><th className="num">Avg decision</th><th className="num">Within IRDAI</th><th className="num">Approval rate</th><th className="num">Pre-authorised</th><th className="num">Settled</th></tr></thead>
        <tbody>{rows.map(r => (
          <tr key={r.name}>
            <td style={{ fontWeight: 600 }}>{r.name}</td><td className="num">{r.total}</td><td className="num">{r.open}</td>
            <td className="num">{mins(r.avg_preauth_minutes)}</td>
            <td className="num">{r.sla_met_pct != null ? <span className={`chip ${r.sla_met_pct >= 90 ? 'green' : r.sla_met_pct >= 60 ? 'amber' : 'red'}`}>{r.sla_met_pct}%</span> : '—'}</td>
            <td className="num">{r.approval_rate != null ? `${r.approval_rate}%` : '—'}</td>
            <td className="num">{inr(r.approved_total)}</td><td className="num">{inr(r.settled_total)}</td>
          </tr>))}</tbody>
      </table></div>
    </div>
  )
}

function Funnel({ s }) {
  const b = s?.by_status || {}
  const stages = [['Intimated', b.intimated], ['Pre-auth sent', b.preauth_submitted], ['Query', b.query], ['Approved', b.approved], ['Final bill', b.final_submitted], ['Settled', b.settled], ['Rejected', b.rejected]]
  const max = Math.max(1, ...stages.map(([, v]) => v || 0))
  return (
    <div className="card">
      <div className="card-head"><h3>Claims by stage</h3><span className="small muted">{s?.total || 0} in total</span></div>
      <div className="card-body stack gap8">{stages.map(([l, v]) => (
        <div key={l} className="funnel-row"><span className="small">{l}</span><div className="bar"><i style={{ width: `${((v || 0) / max) * 100}%` }} /></div><b className="small num">{v || 0}</b></div>))}</div>
    </div>
  )
}

export function DeskHome() {
  const { user } = useApp()
  const [s, list] = useStats()
  const [hosp, setHosp] = useState(null)
  useEffect(() => { if (user.hospital_id) api(`/api/hospitals/${user.hospital_id}`).then(setHosp).catch(() => {}) }, [user.hospital_id])
  const todo = useMemo(() => (list || []).filter(c => ['intimated', 'query', 'approved'].includes(c.status)), [list])
  if (!list || !s) return <Loading />
  return (
    <div className="stack gap16">
      <Guide page="desk" />
      <div className="page-head">
        <div><div className="muted small">Hospital insurance (TPA) desk</div><h1>{hosp?.name || 'All hospitals'}</h1><p>Cashless admissions for your hospital, from intimation to final bill.</p></div>
        <div className="row"><Link to="/claims" className="btn"><Inbox size={16} />Open the desk queue</Link>{user.hospital_id && <Link to={`/hospitals/${user.hospital_id}`} className="btn secondary"><Building2 size={16} />Our profile and tariffs</Link>}</div>
      </div>
      <div className="grid g4">
        <Stat icon={Inbox} label="Waiting for the desk" value={s.awaiting_hospital} sub="New intimations, queries, discharges" tone="amber" />
        <Stat icon={Hourglass} label="Waiting for the insurer" value={s.awaiting_insurer} sub="Pre-auths and final bills sent" />
        <Stat icon={ShieldCheck} label="Approved (cashless)" value={inr(s.approved_total)} sub="Pre-authorised amounts" tone="green" />
        <Stat icon={BadgeIndianRupee} label="Settled to hospital" value={inr(s.settled_total)} sub="Paid by insurers" tone="green" />
      </div>
      <div className="split">
        <div className="card"><div className="card-head"><h2>Needs your action</h2><Link to="/claims" className="small">All claims</Link></div>
          <ClaimTable rows={todo.slice(0, 8)} role="staff" empty="No admissions waiting. New intimations from patients appear here." /></div>
        <div className="stack gap16"><RoleCard role="staff" /><Funnel s={s} /></div>
      </div>
      <Breakdown rows={s.by_insurer} title="Performance by insurer" who="insurer" />
    </div>
  )
}

export function InsurerHome() {
  const { user } = useApp()
  const [s, list] = useStats()
  const queue = useMemo(() => (list || []).filter(c => ['preauth_submitted', 'final_submitted'].includes(c.status))
    .sort((a, b) => new Date(a.sla_running?.started || a.updated_at) - new Date(b.sla_running?.started || b.updated_at)), [list])
  if (!list || !s) return <Loading />
  return (
    <div className="stack gap16">
      <Guide page="insurer" />
      <div className="page-head">
        <div><div className="muted small">Claims operations</div><h1>{user.insurer || 'All insurers'}</h1><p>Cashless decisions with the rules-engine assessment and the IRDAI clock.</p></div>
        <Link to="/claims" className="btn"><Inbox size={16} />Open the claims queue</Link>
      </div>
      <div className="grid g4">
        <Stat icon={Inbox} label="Awaiting your decision" value={s.awaiting_insurer} sub="Oldest first in the queue" tone="amber" />
        <Stat icon={Timer} label="Avg cashless decision" value={mins(s.avg_preauth_minutes)} sub="IRDAI limit: 60 minutes" />
        <Stat icon={Gauge} label="Within IRDAI limits" value={s.sla_met_pct != null ? `${s.sla_met_pct}%` : '—'} sub="Of all decisions taken" tone="green" />
        <Stat icon={BadgeIndianRupee} label="Settled" value={inr(s.settled_total)} sub={`${inr(s.approved_total)} pre-authorised · ${s.approval_rate != null ? `${s.approval_rate}% approved` : 'no decisions yet'}`} tone="green" />
      </div>
      <div className="split">
        <div className="card"><div className="card-head"><h2>Decision queue</h2><Link to="/claims" className="small">All claims</Link></div>
          <ClaimTable rows={queue.slice(0, 8)} role="insurer" empty="Queue is clear. Pre-authorisations sent by hospital desks appear here." /></div>
        <div className="stack gap16"><RoleCard role="insurer" /><Funnel s={s} /></div>
      </div>
      <Breakdown rows={s.by_hospital} title="Network hospital performance" who="hospital" />
    </div>
  )
}

export function AdminHome() {
  const [s, list] = useStats()
  const [sys, setSys] = useState(null)
  useEffect(() => { api('/api/admin/stats').then(setSys).catch(() => setSys({})) }, [])
  if (!list || !s || !sys) return <Loading />
  return (
    <div className="stack gap16">
      <Guide page="adminhome" />
      <div className="page-head">
        <div><div className="muted small">Platform administration</div><h1>Platform overview</h1><p>Usage, model quality, claims across all hospitals and insurers, and the audit trail.</p></div>
        <div className="row"><Link to="/admin" className="btn"><Activity size={16} />Admin console</Link><Link to="/find" className="btn secondary"><Search size={16} />Try a search</Link></div>
      </div>
      <div className="grid g4">
        <Stat icon={Users} label="Users" value={sys.users} sub={`${sys.policies} policies on file`} />
        <Stat icon={ClipboardList} label="Recommendations" value={sys.recommendations} sub={sys.latency_ms_p95 != null ? `p95 latency ${sys.latency_ms_p95} ms` : 'No searches yet'} />
        <Stat icon={FileCheck2} label="Claims" value={s.total} sub={`${s.open} open`} tone="amber" />
        <Stat icon={Gauge} label="Insurer SLA met" value={s.sla_met_pct != null ? `${s.sla_met_pct}%` : '—'} sub="IRDAI turnaround" tone="green" />
      </div>
      <div className="split">
        <div className="card"><div className="card-head"><h2>Open claims</h2><Link to="/claims" className="small">All claims</Link></div>
          <ClaimTable rows={list.filter(open).slice(0, 8)} role="admin" empty="No open claims." /></div>
        <div className="stack gap16"><RoleCard role="admin" /><Funnel s={s} /></div>
      </div>
      <div className="split"><Breakdown rows={s.by_insurer} title="By insurer" who="insurer" /><Breakdown rows={s.by_hospital} title="By hospital" who="hospital" /></div>
    </div>
  )
}
