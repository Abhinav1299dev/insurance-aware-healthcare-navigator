import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { CalendarClock, CheckCircle2, Clock, XCircle } from 'lucide-react'
import { api, fmtDate, inr } from '../api'
import { Loading } from './ui'

const DAY = 86400000

function progress(item, t) {
  if (item.status !== 'waiting') return 1
  const start = new Date(t.policy_start).getTime()
  const end = new Date(item.covered_from).getTime()
  const now = new Date(t.today).getTime()
  return Math.max(0, Math.min(1, (now - start) / Math.max(end - start, DAY)))
}

function when(item) {
  if (item.status === 'excluded') return 'Never covered (permanent exclusion)'
  if (item.status === 'covered') return 'Covered now'
  const d = item.days_left
  const span = d > 60 ? `${Math.round(d / 30.4)} months` : `${d} days`
  return `Covered from ${fmtDate(item.covered_from)} · ${span} to go`
}

/** "When is each treatment covered?" for one policy, with waiting periods counted down. */
export default function CoverTimeline({ policyId, compact = false }) {
  const nav = useNavigate()
  const [t, setT] = useState(null)
  const [all, setAll] = useState(!compact)
  useEffect(() => { if (policyId) api(`/api/policies/${policyId}/timeline`).then(setT).catch(() => setT({ error: true })) }, [policyId])
  if (!t) return <Loading />
  if (t.error) return <div className="muted small">The cover timeline is not available for this policy. Check that it has been processed.</div>
  const items = all ? t.items : t.items.slice(0, 6)
  return (
    <div className="stack gap8">
      <div className="row wrap" style={{ gap: 8 }}>
        <span className="chip amber"><Clock size={13} />{t.counts.waiting || 0} in waiting period</span>
        <span className="chip green"><CheckCircle2 size={13} />{t.counts.covered || 0} covered now</span>
        <span className="chip red"><XCircle size={13} />{t.counts.excluded || 0} excluded</span>
      </div>
      <div className="timeline">
        {items.map(x => (
          <div key={x.procedure} className={`tl-row ${x.status}`}>
            <div className="tl-icon">{x.status === 'covered' ? <CheckCircle2 size={16} /> : x.status === 'waiting' ? <CalendarClock size={16} /> : <XCircle size={16} />}</div>
            <div style={{ minWidth: 0, flex: 1 }}>
              <div className="row between" style={{ gap: 8 }}>
                <b className="tl-label">{x.label}</b>
                <div className="row" style={{ gap: 6 }}>
                  {x.sub_limit ? <span className="chip gray" title="Maximum the insurer pays for this procedure">Cap {inr(x.sub_limit)}</span> : null}
                  {x.clause && <span className="cite" title="Policy clause">{x.clause}</span>}
                </div>
              </div>
              <div className="small muted">{when(x)}</div>
              {x.status === 'waiting' && <div className="bar" style={{ marginTop: 6, height: 6 }}><i style={{ width: `${progress(x, t) * 100}%`, background: 'var(--amber)' }} /></div>}
            </div>
            {x.status === 'covered' && !compact && <button className="btn secondary sm" onClick={() => nav(`/find?procedure=${x.procedure}&policy=${policyId}`)}>Find hospitals</button>}
          </div>
        ))}
      </div>
      {compact && t.items.length > 6 && <button className="btn ghost sm" style={{ alignSelf: 'flex-start' }} onClick={() => setAll(!all)}>{all ? 'Show fewer' : `Show all ${t.items.length} treatments`}</button>}
      <div className="faint small">Accidents skip the {t.initial_wait_days}-day initial wait. Pre-existing conditions are covered from {fmtDate(t.ped_covered_from)} ({t.ped_wait_months}-month wait).</div>
    </div>
  )
}
