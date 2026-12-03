import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { ArrowRight, FileText, History as HistoryIcon, IndianRupee, Search, ShieldCheck, Upload } from 'lucide-react'
import { api, fmtDate, inr, pct } from '../api'
import { useApp } from '../context'
import { Empty, Loading, Stat } from '../components/ui'
import Guide from '../components/Guide'
import CoverTimeline from '../components/CoverTimeline'
import { RoleCard } from '../components/roles'
import HealthCard from '../components/HealthCard'
import { useT } from '../i18n'
import { AdminHome, DeskHome, InsurerHome } from './Homes'
import { ClaimTable, useClaims } from './Claims'

export default function Dashboard() {
  const { user } = useApp()
  if (user.role === 'staff') return <DeskHome />
  if (user.role === 'insurer') return <InsurerHome />
  if (user.role === 'admin') return <AdminHome />
  return <PatientHome />
}

function PatientHome() {
  const { user } = useApp()
  const { t } = useT()
  const claims = useClaims()
  const nav = useNavigate()
  const [policies, setPolicies] = useState(null)
  const [history, setHistory] = useState([])
  useEffect(() => {
    api('/api/policies').then(setPolicies)
    api('/api/recommendations').then(setHistory)
  }, [])
  if (!policies) return <Loading />
  const ready = policies.filter(p => p.status === 'processed')
  const main = ready[0]
  const cov = main?.coverage || {}
  return (
    <div className="stack gap16">
      <Guide page="dashboard" />
      <div className="page-head">
        <div><h1>{t('Good to see you')}, {user.name.split(' ')[0]}</h1><p>{t('Plan a treatment with your insurance cover in view.')}</p></div>
        <button className="btn lg" onClick={() => nav('/find')}><Search size={17} />{t('Find a hospital')}</button>
      </div>

      <div className="grid g4">
        <Stat icon={FileText} label={t('Policies on file')} value={ready.length} sub={`${policies.length - ready.length} pending or failed`} />
        <Stat icon={ShieldCheck} label={t('Sum insured')} value={main ? inr(cov.sum_insured) : '—'} sub={main?.name} tone="green" />
        <Stat icon={HistoryIcon} label={t('Searches')} value={history.length} sub={history[0] ? `Last: ${history[0].procedure_label}` : 'None yet'} />
        <Stat icon={IndianRupee} label={t('Last estimate (top pick)')} value={history[0]?.top_oop != null ? inr(history[0].top_oop) : '—'} sub={history[0]?.top || 'Run a search'} tone="amber" />
      </div>

      <div className="split">
        <div className="card">
          <div className="card-head"><h2>{t('Recent searches')}</h2><Link to="/history" className="small">{t('View all')}</Link></div>
          {history.length ? (
            <table className="table">
              <thead><tr><th>{t('Treatment')}</th><th>{t('Admission')}</th><th>{t('Top hospital')}</th><th style={{ textAlign: 'right' }}>{t('You pay')}</th></tr></thead>
              <tbody>{history.slice(0, 6).map(h => (
                <tr key={h.id} className="click" onClick={() => nav(`/results/${h.id}`)}>
                  <td style={{ fontWeight: 600 }}>{h.procedure_label}</td><td className="muted">{fmtDate(h.admission)}</td>
                  <td>{h.top || <span className="chip red">No eligible hospital</span>}</td>
                  <td className="num" style={{ textAlign: 'right', fontWeight: 600 }}>{h.top_oop != null ? inr(h.top_oop) : '—'}</td>
                </tr>))}</tbody>
            </table>
          ) : <Empty icon={Search} title="No searches yet">Tell us the treatment you need and we will rank hospitals for you.</Empty>}
        </div>

        <div className="card">
          <div className="card-head"><h2>{t('Your cover at a glance')}</h2>{main && <Link to={`/policies/${main.id}`} className="small">{t('Details')}</Link>}</div>
          {main ? (
            <div className="card-body">
              <div className="muted small">{main.insurer}</div>
              <h3 style={{ marginBottom: 14 }}>{main.name}</h3>
              <dl className="kv">
                <dt>{t('Sum insured')}</dt><dd>{inr(cov.sum_insured)}</dd>
                <dt>{t('Room rent limit')}</dt><dd>{cov.room_rent_pct ? `${pct(cov.room_rent_pct, 1)} of SI / day` : cov.room_rent_cap ? `${inr(cov.room_rent_cap)} / day` : '—'}</dd>
                <dt>{t('Co-payment')}</dt><dd>{cov.copay_pct ? `${pct(cov.copay_pct)}${cov.copay_min_age ? ` above age ${cov.copay_min_age}` : ''}` : 'None'}</dd>
                <dt>{t('Deductible')}</dt><dd>{cov.deductible ? inr(cov.deductible) : 'None'}</dd>
                <dt>{t('Pre-existing disease wait')}</dt><dd>{cov.ped_wait_months} {t('months')}</dd>
                <dt>{t('Cover started')}</dt><dd>{fmtDate(cov.policy_start)}</dd>
              </dl>
            </div>
          ) : (
            <Empty icon={Upload} title="No policy yet">
              <p>Upload your policy PDF to get started.</p>
              <button className="btn" style={{ marginTop: 12 }} onClick={() => nav('/policies')}>Upload policy <ArrowRight size={15} /></button>
            </Empty>
          )}
        </div>
      </div>
      <div className="split">
        <div className="card">
          <div className="card-head"><h2>{t('My cashless claims')}</h2><Link to="/claims" className="small">{t('View all')}</Link></div>
          {claims ? <ClaimTable rows={claims.slice(0, 5)} role="patient" empty="Start a cashless claim from a hospital’s admission plan, then track it here." /> : null}
        </div>
        <div className="stack gap16">{main && <HealthCard policyId={main.id} />}<RoleCard role="patient" /></div>
      </div>
      {main && (
        <div className="card">
          <div className="card-head"><div><h2>{t('When is each treatment covered?')}</h2><div className="muted small">Waiting periods and exclusions in {main.name}, counted from today.</div></div>
            <Link to={`/policies/${main.id}`} className="small">{t('Policy details')}</Link></div>
          <div className="card-body"><CoverTimeline policyId={main.id} compact /></div>
        </div>
      )}
    </div>
  )
}
