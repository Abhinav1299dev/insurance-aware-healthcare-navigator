import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { ArrowLeft, ClipboardCheck, FileCheck2, Lightbulb, Phone, Printer } from 'lucide-react'
import { api, fmtDate, inr, pct } from '../api'
import { useApp } from '../context'
import { Empty, Loading, Verdict } from '../components/ui'
import Guide from '../components/Guide'

// Clauses a patient is most likely to need at the billing desk come first.
const PRIORITY = ['sub-limit', 'limit', 'co-pay', 'copay', 'room', 'network', 'cashless']
const weight = (e) => { const t = `${e.title} ${e.text}`.toLowerCase(); const i = PRIORITY.findIndex(k => t.includes(k)); return i < 0 ? 99 : i }

const DOCS = [
  'Health insurance card or policy copy',
  'Photo ID of the patient (Aadhaar, PAN or passport)',
  'Doctor’s advice letter with diagnosis and planned procedure',
  'Recent investigation reports (blood tests, X-ray or scans)',
  'Pre-authorisation form, filled at the hospital insurance (TPA) desk',
  'KYC details of the policyholder',
  'Earlier medical records, if the condition existed before the policy',
]

function steps(h, req) {
  const day = (n) => { const d = new Date(req.admission); d.setDate(d.getDate() + n); return fmtDate(d) }
  if (h.cashless) {
    return [
      [`By ${day(-7)}`, 'Visit the insurance (TPA) desk', `Take the documents below to ${h.name}. The hospital sends the pre-authorisation request to your insurer.`],
      ['Same day', 'Insurer approves cashless', 'Under the IRDAI Master Circular on Health Insurance (May 2024), insurers must decide a cashless request within one hour.'],
      [fmtDate(req.admission), 'Admission', `Carry the approval letter. Ask for a ${h.room_label.toLowerCase()} room at ${inr(h.room_rent)} a day, as planned.`],
      [`Around ${day(h.stay_days)}`, 'Discharge', 'The hospital requests final approval; the circular requires insurers to give it within three hours.'],
      ['At discharge', 'Pay your share', `Your estimated share is ${inr(h.cost.oop)}. The insurer settles ${inr(h.cost.claim)} directly with the hospital.`],
    ]
  }
  return [
    [`Before ${fmtDate(req.admission)}`, 'Inform your insurer', 'This hospital is outside your insurer’s network, so the claim is by reimbursement. Tell the insurer about the planned admission.'],
    [fmtDate(req.admission), 'Admission and treatment', `You pay the hospital bill, estimated at ${inr(h.cost.bill)}.`],
    [`Around ${day(h.stay_days)}`, 'Collect papers at discharge', 'Original bills, payment receipts, discharge summary and all investigation reports.'],
    ['Within your policy’s time limit', 'Submit the claim', `Send the claim form and papers to the insurer. Expected reimbursement: about ${inr(h.cost.claim)}.`],
  ]
}

export default function AdmissionPlan() {
  const { id, hid } = useParams()
  const { user, notify } = useApp()
  const nav = useNavigate()
  const [starting, setStarting] = useState(false)
  const [r, setR] = useState(null)
  const [d, setD] = useState(null)
  const [err, setErr] = useState('')
  const [done, setDone] = useState({})
  useEffect(() => {
    Promise.all([api(`/api/recommendations/${id}`), api(`/api/recommendations/${id}/explain/${hid}`)])
      .then(([a, b]) => { setR(a); setD(b) }).catch(e => setErr(e.message))
  }, [id, hid])
  const startClaim = async () => {
    setStarting(true)
    try {
      const c = await api('/api/claims', { method: 'POST', body: { recommendation_id: Number(id), hospital_id: hid } })
      notify(`Claim ${c.number} started. The hospital insurance desk has been notified.`)
      nav(`/claims/${c.id}`)
    } catch (e) {
      // Already started for this admission: open that claim instead of only showing the error.
      const num = e.message.match(/CL-\d{4}-\d{5}/)?.[0]
      const mine = num && (await api('/api/claims').catch(() => [])).find(x => x.number === num)
      if (mine) { notify(`Claim ${num} is already open for this admission.`); nav(`/claims/${mine.id}`) } else notify(e.message, 'error')
    } finally { setStarting(false) }
  }
  if (err) return <Empty title="Could not build the plan">{err}</Empty>
  if (!r || !d) return <Loading />

  const h = d.hospital, c = h.cost, req = r.request
  const cheaper = (h.room_options || []).filter(o => o.oop < c.oop - 0.5).sort((a, b) => a.oop - b.oop)[0]
  const ticked = Object.values(done).filter(Boolean).length

  return (
    <div className="stack gap16 plan" style={{ maxWidth: 980 }}>
      <div className="row between no-print">
        <Link to={`/results/${id}`} className="row small" style={{ gap: 6 }}><ArrowLeft size={15} />Back to results</Link>
        <div className="row">
          <button className="btn secondary" onClick={() => window.print()}><Printer size={15} />Print or save as PDF</button>
          {d?.hospital?.cashless && user.role === 'patient' && <button className="btn" disabled={starting} onClick={startClaim}><FileCheck2 size={15} />Start cashless claim</button>}
        </div>
      </div>
      <div className="no-print"><Guide page="plan" /></div>

      <div className="card plan-head">
        <div>
          <div className="muted small">Admission plan · prepared {fmtDate(new Date())}</div>
          <h1 style={{ marginTop: 4 }}>{r.procedure_label} at {h.name}</h1>
          <div className="row wrap muted small" style={{ gap: 14, marginTop: 8 }}>
            <span>Patient: <b>{user.name}</b>, age {req.age}</span>
            <span>Policy: <b>{r.policy.name}</b></span>
            <span>Admission: <b>{fmtDate(req.admission)}</b></span>
            <span className="row" style={{ gap: 4 }}><Phone size={13} />{h.phone}</span>
          </div>
        </div>
        <Verdict v={h.verdict} />
      </div>

      <div className="grid g3">
        <div className="card stat"><div className="label">Estimated bill</div><div className="value">{inr(c.bill)}</div><div className="sub">{h.stay_days} days, {h.room_label.toLowerCase()} room</div></div>
        <div className="card stat"><div className="label">Insurer pays</div><div className="value" style={{ color: 'var(--green)' }}>{inr(c.claim)}</div><div className="sub">{pct(c.claim / c.bill)} of the bill</div></div>
        <div className="card stat"><div className="label">Keep ready (your share)</div><div className="value">{inr(c.oop)}</div><div className="sub">{h.cashless ? 'Paid at discharge' : 'Paid upfront, part reimbursed later'}</div></div>
      </div>

      {cheaper && (
        <div className="banner ok"><Lightbulb size={20} style={{ flex: 'none' }} />
          <div><b>Save {inr(c.oop - cheaper.oop)} by choosing a {cheaper.label.toLowerCase()} room</b> ({inr(cheaper.rent)} a day). {cheaper.within_limit
            ? 'It is within your policy’s room limit, so the insurer pays room-linked charges in full.'
            : 'A smaller over-limit gap means a smaller proportionate deduction.'}</div>
        </div>
      )}

      <div className="split">
        <div className="card">
          <div className="card-head"><h2>{h.cashless ? 'Cashless claim: step by step' : 'Reimbursement claim: step by step'}</h2></div>
          <div className="card-body">
            <ol className="steps">
              {steps(h, req).map(([when, title, text]) => (
                <li key={title}><div className="small muted">{when}</div><b>{title}</b><p className="small">{text}</p></li>
              ))}
            </ol>
          </div>
        </div>
        <div className="card">
          <div className="card-head"><h2>Documents to carry</h2><span className="small muted no-print">{ticked}/{DOCS.length} ready</span></div>
          <div className="card-body stack gap8">
            {DOCS.map(doc => (
              <label key={doc} className="check doc"><input type="checkbox" checked={!!done[doc]} onChange={e => setDone({ ...done, [doc]: e.target.checked })} />{doc}</label>
            ))}
            {ticked === DOCS.length && <span className="chip green no-print" style={{ alignSelf: 'flex-start' }}><ClipboardCheck size={13} />All documents ready</span>}
          </div>
        </div>
      </div>

      <div className="card">
        <div className="card-head"><h2>Policy clauses to know</h2><span className="small muted">Quote these if the bill is questioned</span></div>
        <div className="card-body stack gap8">
          {[...d.evidence].sort((a, b) => weight(a) - weight(b)).slice(0, 5).map(e => (
            <div key={e.code} className="clause"><div className="row"><span className="cite">{e.code}</span><b>{e.title}</b><span className="faint small">Page {e.page}</span></div><p>{e.text}</p></div>
          ))}
        </div>
      </div>

      <div className="faint small">This plan is an estimate from your policy wording and the hospital’s published package. The insurer makes the final claim decision. Demo data is fictional.</div>
    </div>
  )
}
