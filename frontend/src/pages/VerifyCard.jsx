import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { BadgeCheck, HeartPulse, ShieldAlert } from 'lucide-react'
import { api, fmtDate } from '../api'
import { CardFace } from '../components/HealthCard'
import { LangSelect, useT } from '../i18n'

/** Public page opened by scanning an e-health card's QR code at the hospital desk. */
export default function VerifyCard() {
  const { token } = useParams()
  const { t } = useT()
  const [c, setC] = useState(null)
  const [err, setErr] = useState('')
  useEffect(() => { api(`/api/verify/${encodeURIComponent(token)}`).then(setC).catch(e => setErr(e.message)) }, [token])
  return (
    <div className="verify-page">
      <header className="land-nav">
        <div className="row" style={{ gap: 10 }}><div className="brand-mark"><HeartPulse size={18} color="#fff" /></div><b>CareNavigator</b></div>
        <div className="row"><LangSelect /><Link to="/login" className="btn ghost">{t('Sign in')}</Link></div>
      </header>
      <main className="verify-main">
        {err && (
          <div className="card card-pad verify-bad">
            <ShieldAlert size={36} /><h1>Card not verified</h1>
            <p>{err}. The QR code may be damaged or edited. Ask the patient for the policy copy and photo ID.</p>
          </div>
        )}
        {!err && !c && <div className="spinner dark" style={{ margin: '80px auto' }} />}
        {c && c.status !== 'active' && (
          <div className="banner warn"><ShieldAlert size={22} style={{ flex: 'none' }} /><div><b>Card found, cover not yet active</b><div className="small">The policy is still being processed. Ask the patient for the policy copy.</div></div></div>
        )}
        {c && c.status === 'active' && (
          <div className="stack gap16">
            <div className="banner ok"><BadgeCheck size={22} style={{ flex: 'none' }} />
              <div><b>{t('Verified')}: {c.card_number}</b><div className="small">Signature checked by CareNavigator on {fmtDate(c.verified_on)}. Match the name with the patient’s photo ID.</div></div></div>
            <CardFace c={c} verified />
            <p className="faint small">Only the facts a hospital needs are shown here. Demo data: the policies and people in this project are fictional.</p>
          </div>
        )}
      </main>
    </div>
  )
}
