import { useEffect, useState } from 'react'
import { CheckCircle2, Clock, Timer } from 'lucide-react'
import { useT } from '../i18n'

// What each role is for, shown on its home page and on the sign-in page.
export const ROLES = {
  patient: {
    title: 'Patient',
    tagline: 'Plan treatment with your cover in view',
    can: [
      'Upload your policy and see what it really covers',
      'Find hospitals ranked by what you will pay',
      'See why each hospital ranks where it does, with policy clauses',
      'Start a cashless claim and track it live',
      'Print an admission plan with a document checklist',
    ],
  },
  staff: {
    title: 'Hospital insurance desk',
    tagline: 'Pre-authorisations and billing for your hospital',
    can: [
      'Receive cashless intimations from patients',
      'Check documents and send the pre-authorisation',
      'Answer insurer queries',
      'Submit the final bill at discharge',
      'Keep room tariffs and procedure packages up to date',
    ],
  },
  insurer: {
    title: 'Insurer claims officer',
    tagline: 'Decide cashless claims fairly and on time',
    can: [
      'Review each pre-authorisation with the rules-engine assessment',
      'Approve, raise a query or reject, always with a reason',
      'Every decision is timed against the IRDAI limits (1 hour cashless, 3 hours discharge)',
      'Settle the final bill at discharge',
      'Amounts above the policy’s payable limit are blocked',
    ],
  },
  admin: {
    title: 'Platform administrator',
    tagline: 'Run and audit the whole platform',
    can: [
      'Monitor system health and the ranking model',
      'Retrain the ranker with patient feedback',
      'Manage users and their roles',
      'Review the audit log of every API call',
      'See all claims across hospitals and insurers',
    ],
  },
}

export function RoleCard({ role }) {
  const r = ROLES[role]
  const { t } = useT()
  if (!r) return null
  return (
    <div className="card role-card">
      <div className="card-head"><div><h3>{t('What you can do here')}</h3><div className="muted small">{t(r.tagline)}</div></div></div>
      <ul className="role-list">{r.can.map(c => <li key={c}><CheckCircle2 size={15} />{t(c)}</li>)}</ul>
    </div>
  )
}

export const STATUS_TONE = {
  intimated: 'gray', preauth_submitted: 'blue', query: 'amber', approved: 'green', rejected: 'red',
  final_submitted: 'blue', settled: 'green', cancelled: 'gray',
}

export function ClaimStatus({ status, label }) {
  const { t } = useT()
  return <span className={`chip ${STATUS_TONE[status] || 'gray'}`}>{t(label)}</span>
}

const fmtClock = (min) => {
  const s = Math.max(0, Math.round(min * 60))
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), sec = s % 60
  return h ? `${h}h ${String(m).padStart(2, '0')}m` : `${m}:${String(sec).padStart(2, '0')}`
}

/** IRDAI turnaround clock: counts up live while the insurer has not decided. */
export function SlaClock({ sla, compact = false }) {
  const [now, setNow] = useState(() => Date.now())
  useEffect(() => {
    if (!sla?.running) return undefined
    const t = setInterval(() => setNow(Date.now()), 1000)
    return () => clearInterval(t)
  }, [sla?.running])
  if (!sla) return null
  const minutes = sla.running ? (now - new Date(sla.started).getTime()) / 60000 : sla.minutes
  const ok = minutes <= sla.limit_min
  const left = sla.limit_min - minutes
  const tone = !ok ? 'red' : sla.running && left < sla.limit_min * 0.25 ? 'amber' : 'green'
  const what = sla.stage === 'final_submitted' ? 'discharge approval' : 'cashless decision'
  if (compact) {
    return <span className={`chip ${tone}`}><Timer size={13} />{sla.running ? (ok ? `${fmtClock(left)} left` : `${fmtClock(-left)} over`) : `${fmtClock(minutes)}${ok ? '' : ' (late)'}`}</span>
  }
  return (
    <div className={`sla sla-${tone}`}>
      {sla.running ? <Timer size={18} /> : ok ? <CheckCircle2 size={18} /> : <Clock size={18} />}
      <div>
        <b>{sla.running ? (ok ? `${fmtClock(left)} left` : `${fmtClock(-left)} past the limit`) : `Decided in ${fmtClock(minutes)}`}</b>
        <div className="small">IRDAI limit for a {what}: {sla.limit_min >= 60 ? `${sla.limit_min / 60} hour${sla.limit_min > 60 ? 's' : ''}` : `${sla.limit_min} min`}{!sla.running && (ok ? ', met' : ', missed')}</div>
      </div>
    </div>
  )
}
