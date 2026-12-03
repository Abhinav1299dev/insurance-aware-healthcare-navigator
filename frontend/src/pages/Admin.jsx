import { useEffect, useState } from 'react'
import { Activity, Building2, FileText, Gauge, RefreshCw, ThumbsUp, Users } from 'lucide-react'
import { api, fmtTime, titleCase } from '../api'
import { useApp } from '../context'
import Guide from '../components/Guide'
import { Loading, Stat } from '../components/ui'

const FEATURE_LABEL = { cashless: 'Cashless network', affordability: 'Affordability', proximity: 'Distance', nabh: 'NABH', volume: 'Specialty volume', rating: 'Rating' }

export default function Admin() {
  const { user, notify } = useApp()
  const isAdmin = user.role === 'admin'
  const [tab, setTab] = useState('overview')
  const [stats, setStats] = useState(null)
  const [rk, setRk] = useState(null)
  const [users, setUsers] = useState(null)
  const [orgs, setOrgs] = useState({ hospitals: [], insurers: [] })
  const [audit, setAudit] = useState(null)
  const [busy, setBusy] = useState(false)
  useEffect(() => {
    api('/api/admin/stats').then(setStats); api('/api/admin/ranker').then(setRk)
    if (isAdmin) { api('/api/admin/users').then(setUsers); api('/api/admin/organisations').then(setOrgs).catch(() => {}); api('/api/admin/audit?limit=200').then(setAudit) }
  }, [isAdmin])
  const retrain = async () => {
    setBusy(true)
    try { const m = await api('/api/admin/ranker/retrain', { method: 'POST' }); setRk(await api('/api/admin/ranker')); notify(`Retrained: nDCG@3 ${m.valid_ndcg_at_3} with ${m.feedback_rows} feedback rows`) }
    catch (e) { notify(e.message, 'error') } finally { setBusy(false) }
  }
  // A desk user needs a hospital and a claims officer an insurer; they see only that organisation's claims.
  const setRole = async (u, role, active, org = {}) => {
    const body = { role, active, ...org }
    if (role === 'staff' && !org.hospital_id && !u.hospital_id) body.hospital_id = orgs.hospitals[0]?.id
    if (role === 'insurer' && !org.insurer && !u.insurer) body.insurer = orgs.insurers[0]
    try { const r = await api(`/api/admin/users/${u.id}`, { method: 'PATCH', body }); setUsers(users.map(x => (x.id === u.id ? r : x))); notify('User updated') }
    catch (e) { notify(e.message, 'error') }
  }
  if (!stats) return <Loading />
  const maxProc = Math.max(1, ...Object.values(stats.by_procedure))
  const tabs = [['overview', 'Overview'], ['ranker', 'Ranking model'], ...(isAdmin ? [['users', 'Users'], ['audit', 'Audit log']] : [])]

  return (
    <div className="stack gap16">
      <Guide page="admin" />
      <div className="page-head"><div><h1>Admin console</h1><p>System health, the ranking model, users and the audit trail.</p></div></div>
      <div className="tabs">{tabs.map(([k, l]) => <button key={k} className={tab === k ? 'on' : ''} onClick={() => setTab(k)}>{l}</button>)}</div>

      {tab === 'overview' && <>
        <div className="grid g4">
          <Stat icon={Users} label="Users" value={stats.users} />
          <Stat icon={FileText} label="Policies processed" value={stats.policies} sub={Object.entries(stats.policies_by_method).map(([k, v]) => `${v} ${k}`).join(' · ')} />
          <Stat icon={Building2} label="Hospitals" value={stats.hospitals} />
          <Stat icon={Activity} label="Recommendations" value={stats.recommendations} sub={stats.latency_ms_p95 != null ? `p95 latency ${stats.latency_ms_p95} ms` : ''} />
        </div>
        <div className="grid g2">
          <div className="card"><div className="card-head"><h3>Searches by procedure</h3></div>
            <div className="card-body stack gap8">{Object.entries(stats.by_procedure).sort((a, b) => b[1] - a[1]).map(([k, v]) => (
              <div key={k} className="shap" style={{ gridTemplateColumns: '170px 1fr 40px' }}><span>{titleCase(k)}</span><div className="bar"><i style={{ width: `${(v / maxProc) * 100}%` }} /></div><span className="num small">{v}</span></div>))}
              {!Object.keys(stats.by_procedure).length && <span className="muted">No searches yet</span>}</div></div>
          <div className="card"><div className="card-head"><h3>User feedback</h3></div>
            <div className="card-body"><Stat icon={ThumbsUp} label="Marked helpful" value={stats.helpful_rate != null ? `${Math.round(stats.helpful_rate * 100)}%` : '—'} sub={`${stats.feedback} responses`} tone="green" /></div></div>
        </div>
      </>}

      {tab === 'ranker' && rk && (
        <div className="grid g2">
          <div className="card">
            <div className="card-head"><h3>{rk.kind === 'lightgbm' ? 'LightGBM LambdaRank' : 'Linear utility (fallback)'}</h3>
              {isAdmin && rk.kind === 'lightgbm' && <button className="btn secondary sm" onClick={retrain} disabled={busy}>{busy ? <span className="spinner dark" /> : <RefreshCw size={14} />}Retrain with feedback</button>}</div>
            <div className="card-body">
              <dl className="kv">
                <dt>Validation nDCG@3</dt><dd>{rk.meta.valid_ndcg_at_3 ?? '—'}</dd>
                <dt>Training groups / rows</dt><dd>{rk.meta.groups} / {rk.meta.rows}</dd>
                <dt>Feedback rows used</dt><dd>{rk.meta.feedback_rows ?? 0}</dd>
                <dt>Trees (best iteration)</dt><dd>{rk.meta.best_iteration}</dd>
                <dt>Trained</dt><dd>{fmtTime(rk.meta.trained_at)}</dd>
              </dl>
              <div className="banner warn small" style={{ marginTop: 14 }}><Gauge size={16} style={{ flex: 'none' }} />Label source: {rk.meta.label_source}. Synthetic labels stand in until enough real outcome data is collected.</div>
            </div>
          </div>
          <div className="card"><div className="card-head"><h3>Feature importance (gain)</h3></div>
            <div className="card-body stack gap8">{Object.entries(rk.importance).sort((a, b) => b[1] - a[1]).map(([k, v]) => (
              <div key={k} className="shap" style={{ gridTemplateColumns: '150px 1fr 50px' }}><span>{FEATURE_LABEL[k]}</span><div className="bar"><i style={{ width: `${v * 100}%` }} /></div><span className="num small">{(v * 100).toFixed(1)}%</span></div>))}</div></div>
        </div>
      )}

      {tab === 'users' && (users ? (
        <div className="card"><table className="table">
          <thead><tr><th>Name</th><th>Email</th><th>Role</th><th>Organisation</th><th>Status</th><th>Joined</th></tr></thead>
          <tbody>{users.map(u => (
            <tr key={u.id}><td style={{ fontWeight: 600 }}>{u.name}</td><td className="muted">{u.email}</td>
              <td><select className="input" style={{ height: 32, width: 120 }} value={u.role} disabled={u.id === user.id} onChange={e => setRole(u, e.target.value, u.active)}>{['patient', 'staff', 'insurer', 'admin'].map(r => <option key={r}>{r}</option>)}</select></td>
              <td>{u.role === 'staff' ? <select className="input" style={{ height: 32, width: 210 }} aria-label="Hospital" value={u.hospital_id || ''} onChange={e => setRole(u, u.role, u.active, { hospital_id: e.target.value })}>{orgs.hospitals.map(h => <option key={h.id} value={h.id}>{h.name}</option>)}</select>
                : u.role === 'insurer' ? <select className="input" style={{ height: 32, width: 210 }} aria-label="Insurance company" value={u.insurer || ''} onChange={e => setRole(u, u.role, u.active, { insurer: e.target.value })}>{orgs.insurers.map(n => <option key={n}>{n}</option>)}</select>
                : <span className="faint small">—</span>}</td>
              <td><label className="check"><input type="checkbox" checked={u.active} disabled={u.id === user.id} onChange={e => setRole(u, u.role, e.target.checked)} />{u.active ? 'Active' : 'Disabled'}</label></td>
              <td className="muted">{fmtTime(u.created_at)}</td></tr>))}</tbody></table></div>) : <Loading />)}

      {tab === 'audit' && (audit ? (
        <div className="card"><table className="table">
          <thead><tr><th>Time</th><th>User</th><th>Action</th><th>Request</th><th>Status</th><th style={{ textAlign: 'right' }}>ms</th></tr></thead>
          <tbody>{audit.map(a => (
            <tr key={a.id}><td className="muted small">{fmtTime(a.ts)}</td><td>{a.user || <span className="faint">anonymous</span>}</td><td><span className="chip gray">{a.action}</span></td>
              <td className="mono small">{a.method} {a.path}</td><td><span className={`chip ${a.status < 300 ? 'green' : a.status < 500 ? 'amber' : 'red'}`}>{a.status}</span></td><td className="num" style={{ textAlign: 'right' }}>{a.ms}</td></tr>))}</tbody></table></div>) : <Loading />)}
    </div>
  )
}
