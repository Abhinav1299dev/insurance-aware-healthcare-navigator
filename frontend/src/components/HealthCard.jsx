import { useEffect, useState } from 'react'
import { createPortal } from 'react-dom'
import QRCode from 'qrcode'
import { HeartPulse, Printer, ShieldCheck } from 'lucide-react'
import { api, fmtDate, inr } from '../api'
import { useT } from '../i18n'

export function useQr(text) {
  const [src, setSrc] = useState('')
  useEffect(() => {
    if (!text) return
    QRCode.toDataURL(text, { margin: 1, width: 220, errorCorrectionLevel: 'M', color: { dark: '#0f172a', light: '#ffffff' } })
      .then(setSrc).catch(() => setSrc(''))
  }, [text])
  return src
}

export function CardFace({ c, qr, verified = false }) {
  const { t } = useT()
  return (
    <div className="ecard">
      <div className="ecard-top">
        <div className="row" style={{ gap: 8 }}><div className="brand-mark sm"><HeartPulse size={14} color="#fff" /></div><b>CareNavigator</b></div>
        <span className="ecard-tag">{verified ? <><ShieldCheck size={13} />{t('Genuine card')}</> : t('E-health card')}</span>
      </div>
      <div className="ecard-body">
        <div className="ecard-info">
          <div className="ecard-insurer">{c.insurer}</div>
          <div className="ecard-name">{c.holder}</div>
          <div className="ecard-num mono">{c.card_number}</div>
          <dl>
            <dt>{t('Plan')}</dt><dd>{c.plan}</dd>
            <dt>{t('Sum insured')}</dt><dd>{inr(c.sum_insured)}</dd>
            <dt>{t('Room limit / day')}</dt><dd>{c.room_limit ? inr(c.room_limit) : t('No room limit')}</dd>
            <dt>{t('Valid from')}</dt><dd>{fmtDate(c.policy_start)}</dd>
          </dl>
        </div>
        {qr && <figure className="ecard-qr"><img src={qr} alt={t('Scan to verify')} /><figcaption>{t('Scan to verify')}</figcaption></figure>}
      </div>
      <div className="ecard-foot">
        <span>{t('Treatments covered now')}: <b>{c.covered_now}</b></span>
        <span>{t('Still in waiting period')}: <b>{c.waiting}</b></span>
      </div>
    </div>
  )
}

// Print only the card: the rest of the page is hidden while the print dialog is open.
function printCard() {
  document.body.classList.add('print-card')
  const done = () => { document.body.classList.remove('print-card'); window.removeEventListener('afterprint', done) }
  window.addEventListener('afterprint', done)
  window.print()
}

/** The patient's e-health card for one policy, with a QR code the hospital desk can scan. */
export default function HealthCard({ policyId }) {
  const { t } = useT()
  const [c, setC] = useState(null)
  useEffect(() => { if (policyId) api(`/api/policies/${policyId}/card`).then(setC).catch(() => setC(null)) }, [policyId])
  const qr = useQr(c ? `${import.meta.env.VITE_PUBLIC_URL || location.origin}/verify/${c.token}` : '')
  if (!c) return null
  return (
    <div className="card">
      <div className="card-head">
        <div><h2>{t('E-health card')}</h2><div className="muted small">{t('Show this at the hospital insurance desk')}</div></div>
        <button className="btn secondary sm no-print" onClick={printCard}><Printer size={14} />{t('Print card')}</button>
      </div>
      <div className="card-body ecard-wrap"><CardFace c={c} qr={qr} /></div>
      {/* A copy outside the app shell, shown only when "Print card" prints, so nothing else is printed. */}
      {createPortal(<div className="print-copy print-area"><CardFace c={c} qr={qr} /></div>, document.body)}
    </div>
  )
}
