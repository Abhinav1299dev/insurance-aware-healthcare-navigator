import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft, Building2, CheckCircle2, CircleAlert, FileCheck2, FileText, Image, Info, Paperclip, ShieldCheck, Stethoscope, Upload, UserRound, XCircle } from 'lucide-react'
import { useT } from '../i18n'
import { Confetti } from '../components/motion'
import { api, fmtDate, fmtTime, inr, pct } from '../api'
import { useApp } from '../context'
import { Empty, Loading } from '../components/ui'
import Guide from '../components/Guide'
import { ClaimStatus, SlaClock } from '../components/roles'

const STEPS = [
  ['intimated', 'Intimated', 'Patient'],
  ['preauth_submitted', 'Pre-auth sent', 'Hospital desk'],
  ['approved', 'Approved', 'Insurer'],
  ['final_submitted', 'Final bill', 'Hospital desk'],
  ['settled', 'Settled', 'Insurer'],
]
const STEP_OF = { intimated: 0, preauth_submitted: 1, query: 1, approved: 2, rejected: 2, final_submitted: 3, settled: 4, cancelled: 0 }
const ROLE_LABEL = { patient: 'Patient', staff: 'Hospital desk', insurer: 'Insurer', admin: 'Admin', system: 'System' }
const RULE_LABEL = { initial_waiting_period: 'Initial waiting period', specific_waiting_period: 'Procedure waiting period', ped_waiting_period: 'Pre-existing disease wait',
  permanent_exclusion: 'Permanent exclusions', network_cashless: 'Network / cashless', sum_insured_available: 'Sum insured available' }

function Stepper({ c }) {
  const { t } = useT()
  const at = STEP_OF[c.status] ?? 0
  const bad = c.status === 'rejected' || c.status === 'cancelled'
  return (
    <div className="stepper">
      {STEPS.map(([k, l, who], i) => {
        const state = c.status === 'settled' || i < at ? 'done' : i === at ? (bad ? 'bad' : c.status === 'query' ? 'warn' : 'now') : ''
        const text = i === at && (c.status === 'query' || bad) ? c.status_label : l
        return (
          <div key={k} className={`step ${state}`}>
            <div className="dot">{state === 'done' ? <CheckCircle2 size={16} /> : state === 'bad' ? <XCircle size={16} /> : i + 1}</div>
            <div><b>{t(text)}</b><div className="small faint">{t(who)}</div></div>
          </div>)
      })}
    </div>
  )
}

function Assessment({ a, role }) {
  if (!a) return null
  if (!a.available) return <div className="banner warn small">{a.reason}</div>
  const c = a.cost
  const icon = (l) => (l === 'block' ? <XCircle size={16} color="var(--red)" /> : l === 'warn' ? <CircleAlert size={16} color="var(--amber)" /> : <Info size={16} color="var(--primary)" />)
  return (
    <div className="card">
      <div className="card-head">
        <div><h3>{role === 'insurer' || role === 'admin' ? 'Claims assistant' : 'Policy assessment'}</h3>
          <div className="muted small">Same rules engine as the recommendation, on the {a.basis}. It recommends; the claims officer decides.</div></div>
        <span className={`chip ${a.recommendation === 'approve' ? 'green' : 'red'}`}>{a.recommendation === 'approve' ? `Recommend approve ${inr(a.payable)}` : 'Recommend reject'}</span>
      </div>
      <div className="card-body grid g2">
        <div className="waterfall">
          <div className="line"><span>{a.basis === 'final bill' ? 'Final bill' : 'Estimated bill'}</span><b className="num">{inr(c.bill)}</b></div>
          {c.bill - c.after_proration > 0.5 && <div className="line"><span className="muted">Room-rent proration ({pct(c.proration_factor)} paid)</span><span className="num neg">− {inr(c.bill - c.after_proration)}</span></div>}
          {c.after_proration - c.after_sub_limit > 0.5 && <div className="line"><span className="muted">Procedure sub-limit</span><span className="num neg">− {inr(c.after_proration - c.after_sub_limit)}</span></div>}
          {c.after_sub_limit - c.after_deductible > 0.5 && <div className="line"><span className="muted">Deductible</span><span className="num neg">− {inr(c.after_sub_limit - c.after_deductible)}</span></div>}
          {c.after_deductible - c.claim > 0.5 && <div className="line"><span className="muted">Co-payment ({pct(c.copay_applied)})</span><span className="num neg">− {inr(c.after_deductible - c.claim)}</span></div>}
          <div className="line total"><span>Payable by insurer</span><span className="num" style={{ color: 'var(--green)' }}>{inr(a.payable)}</span></div>
          <div className="line"><span className="muted">Patient pays</span><span className="num">{inr(c.bill - a.payable)}</span></div>
        </div>
        <div className="stack gap8">
          {a.flags.map(f => (
            <div key={f.text} className="row" style={{ alignItems: 'flex-start' }}>{icon(f.level)}<span className="small" style={{ flex: 1 }}>{f.text}</span>{f.clause && <span className="cite">{f.clause}</span>}</div>))}
          <div className="divider" />
          {a.rules.map(x => (
            <div key={x.rule} className="row small" style={{ alignItems: 'flex-start' }}>
              {x.passed ? <CheckCircle2 size={15} color="var(--green)" /> : x.blocking ? <XCircle size={15} color="var(--red)" /> : <CircleAlert size={15} color="var(--amber)" />}
              <span style={{ flex: 1 }}><b>{RULE_LABEL[x.rule] || x.rule}</b> <span className="muted">· {x.reason}</span></span>{x.clause && <span className="cite">{x.clause}</span>}
            </div>))}
        </div>
      </div>
    </div>
  )
}

const DONE = {
  submit: 'Pre-authorisation sent. The insurer has 1 hour to decide.',
  respond: 'Reply sent to the insurer. A new 1-hour clock has started.',
  approve: 'Cashless approved. The patient and hospital desk have been notified.',
  query: 'Query sent to the hospital desk.',
  reject: 'Claim rejected. The patient and hospital desk have been notified.',
  discharge: 'Final bill submitted. The insurer has 3 hours to settle.',
  settle: 'Claim settled. Payment goes directly to the hospital.',
  cancel: 'Claim cancelled.',
}

function Actions({ c, onDone }) {
  const { notify } = useApp()
  const [form, setForm] = useState(null)
  const [busy, setBusy] = useState(false)
  if (!c.actions.length) return null
  const open = (a) => {
    const amount = a.action === 'approve' || a.action === 'settle' ? Math.round(c.assessment?.payable || 0) : a.action === 'discharge' ? Math.round(c.estimate?.bill || 0) : ''
    setForm({ ...a, amount, note: '' })
  }
  const send = async () => {
    setBusy(true)
    try {
      const body = { action: form.action, note: form.note }
      if (form.needs_amount) body.amount = Number(form.amount)
      onDone(await api(`/api/claims/${c.id}/actions`, { method: 'POST', body }))
      notify(DONE[form.action] || `${form.label}: done`); setForm(null)
    } catch (e) { notify(e.message, 'error') } finally { setBusy(false) }
  }
  const tone = (a) => (a === 'reject' || a === 'cancel' ? 'secondary danger-text' : a === 'query' ? 'secondary' : '')
  return (
    <div className="card action-card">
      <div className="card-head"><h3>Your next step</h3></div>
      <div className="card-body stack">
        {!form ? <div className="row wrap">{c.actions.map(a => <button key={a.action} className={`btn ${tone(a.action)}`} onClick={() => open(a)}>{a.label}</button>)}</div> : (
          <div className="stack">
            <b>{form.label}</b>
            {form.needs_amount && <label className="field">{form.action === 'discharge' ? 'Final bill amount (₹)' : 'Amount (₹)'}
              <input className="input" type="number" min="1" value={form.amount} onChange={e => setForm({ ...form, amount: e.target.value })} />
              {(form.action === 'approve' || form.action === 'settle') && <span className="hint">Payable limit from the policy: {inr(c.assessment?.payable)}. Higher amounts are refused.</span>}</label>}
            <label className="field">{form.needs_note ? 'Note (required)' : 'Note (optional)'}
              <textarea className="input" rows={3} value={form.note} placeholder={form.action === 'query' ? 'What does the insurer need?' : form.action === 'reject' ? 'Reason, with the policy clause' : ''} onChange={e => setForm({ ...form, note: e.target.value })} /></label>
            {form.action === 'approve' && c.assessment?.recommendation === 'reject' && <div className="banner warn small">The policy rules block this claim (payable ₹0). Raise a query or reject it with the clause instead.</div>}
            <div className="row"><button className="btn" disabled={busy || (form.needs_note && !form.note.trim()) || (form.needs_amount && !(Number(form.amount) > 0))} onClick={send}>{busy ? <span className="spinner" /> : 'Confirm'}</button><button className="btn ghost" onClick={() => setForm(null)}>Cancel</button></div>
          </div>)}
      </div>
    </div>
  )
}

function Documents({ c, onDone }) {
  const { user, notify } = useApp()
  const { t } = useT()
  const [busy, setBusy] = useState('')
  const editable = ['staff', 'admin'].includes(user.role) && ['intimated', 'query'].includes(c.status)
  const canUpload = c.open && user.role !== 'insurer'
  const byKind = (d) => c.files.filter(f => f.kind === d)
  const upload = async (kind, file) => {
    if (!file) return
    if (file.size > 10 * 1024 * 1024) { notify('File larger than 10 MB', 'error'); return }
    const form = new FormData(); form.append('kind', kind); form.append('file', file)
    setBusy(kind)
    try { onDone(await api(`/api/claims/${c.id}/files`, { method: 'POST', form })); notify(`${kind}: uploaded`) } catch (e) { notify(e.message, 'error') } finally { setBusy('') }
  }
  const toggle = async (d) => {
    const docs = c.documents.includes(d) ? c.documents.filter(x => x !== d) : [...c.documents, d]
    try { onDone(await api(`/api/claims/${c.id}/documents`, { method: 'PUT', body: { documents: docs } })) } catch (e) { notify(e.message, 'error') }
  }
  const req = c.required_documents.filter(d => c.documents.includes(d)).length
  return (
    <div className="card">
      <div className="card-head"><div><h3>{t('Documents')}</h3>{canUpload && <div className="faint small">{t('PDF, JPG or PNG, up to 10 MB')}</div>}</div><span className={`chip ${req === c.required_documents.length ? 'green' : 'amber'}`}>{req}/{c.required_documents.length} required</span></div>
      <div className="card-body stack gap8">
        {[...c.required_documents.map(d => [d, true]), ...c.optional_documents.map(d => [d, false])].map(([d, required]) => (
          <div key={d} className="doc-row">
            <label className="check doc"><input type="checkbox" disabled={!editable} checked={c.documents.includes(d)} onChange={() => toggle(d)} />
              <span>{d}{!required && <span className="faint small"> (if applicable)</span>}</span></label>
            <div className="doc-files">
              {byKind(d).map(f => <FileLink key={f.id} c={c} f={f} />)}
              {canUpload && <label className={`btn ghost sm upload-btn ${busy === d ? 'busy' : ''}`} title={`Upload: ${d}`}>
                <Upload size={13} />{busy === d ? '…' : t('Upload')}
                <input type="file" accept="application/pdf,image/png,image/jpeg" hidden disabled={!!busy} onChange={(e) => { upload(d, e.target.files[0]); e.target.value = '' }} /></label>}
            </div>
          </div>))}
        {c.files.filter(f => f.kind === 'Other').map(f => <div key={f.id} className="doc-row"><span className="small">Other</span><div className="doc-files"><FileLink c={c} f={f} /></div></div>)}
        {!editable && c.status === 'intimated' && <div className="faint small">The hospital insurance desk confirms documents when the patient arrives.</div>}
      </div>
    </div>
  )
}

function FileLink({ c, f }) {
  const Icon = f.content_type === 'application/pdf' ? FileText : Image
  return (
    <a className="file-chip" href={`${import.meta.env.VITE_API_URL || ''}/api/claims/${c.id}/files/${f.id}`} target="_blank" rel="noopener noreferrer"
      title={`${f.filename} · ${(f.size / 1024).toFixed(0)} KB · uploaded by ${f.uploaded_by} on ${fmtTime(f.created_at)}`}>
      <Icon size={13} />{f.filename.length > 22 ? `${f.filename.slice(0, 20)}…` : f.filename}<Paperclip size={11} />
    </a>
  )
}

export default function ClaimDetail() {
  const { id } = useParams()
  const { user } = useApp()
  const [c, setC] = useState(null)
  const [err, setErr] = useState('')
  const [party, setParty] = useState(0)
  const prev = useRef(null)
  const load = useCallback(() => api(`/api/claims/${id}`).then((x) => { setC(x); setErr('') })
    // A failed refresh keeps the last good copy on screen; only a failed first load shows the error.
    .catch(e => setC(prev => { if (!prev) setErr(e.message); return prev })), [id])
  useEffect(() => { // celebrate when the claim becomes approved or settled while it is open on screen
    if (!c) return
    if (prev.current && prev.current !== c.status && ['approved', 'settled'].includes(c.status)) setParty(Date.now())
    prev.current = c.status
  }, [c])
  useEffect(() => { load() }, [load])
  useEffect(() => { const t = setInterval(() => { if (!document.hidden) load() }, 15000); return () => clearInterval(t) }, [load]) // other parties act too
  if (err) return <Empty title="Claim not found">{err}</Empty>
  if (!c) return <Loading />
  const sla = c.sla[c.sla.length - 1]
  const req = c.request

  return (
    <div className="stack gap16">
      <Confetti fire={party} />
      <Link to="/claims" className="row small" style={{ gap: 6 }}><ArrowLeft size={15} />All claims</Link>
      <Guide page="claim" />
      <div className="page-head">
        <div>
          <div className="row" style={{ gap: 8 }}><span className="mono muted">{c.number}</span><ClaimStatus status={c.status} label={c.status_label} /></div>
          <h1 style={{ marginTop: 6 }}>{c.procedure_label} · {c.hospital_name}</h1>
          <p>Planned admission {fmtDate(req.admission)} · {c.patient.name}, age {c.patient.age} · {c.insurer}</p>
        </div>
        {sla && <SlaClock sla={sla} />}
      </div>

      <div className="card card-pad"><Stepper c={c} /></div>

      {c.status === 'query' && <div className="banner warn"><CircleAlert size={20} style={{ flex: 'none' }} /><div><b>The insurer raised a query.</b> {c.events.filter(e => e.action === 'query').slice(-1)[0]?.note}</div></div>}
      {c.status === 'rejected' && <div className="banner danger"><XCircle size={20} style={{ flex: 'none' }} /><div><b>Pre-authorisation rejected.</b> {c.events.filter(e => e.action === 'reject').slice(-1)[0]?.note} The patient may still claim by reimbursement, or ask the insurer’s grievance cell to review.</div></div>}
      {c.status === 'settled' && <div className="banner ok"><ShieldCheck size={20} style={{ flex: 'none' }} /><div><b>Claim settled.</b> Insurer paid {inr(c.settled_amount)} directly to the hospital; patient’s share {inr(c.final_bill - c.settled_amount)}.</div></div>}

      <div className="grid g4">
        <div className="card stat"><div className="label"><Stethoscope size={14} />Estimate at intimation</div><div className="value">{inr(c.estimate?.claim)}</div><div className="sub">of {inr(c.estimate?.bill)} bill</div></div>
        <div className="card stat"><div className="label"><ShieldCheck size={14} />Pre-auth approved</div><div className="value">{c.approved_amount != null ? inr(c.approved_amount) : '—'}</div><div className="sub">{c.approved_amount != null ? 'Cashless limit at the hospital' : 'Awaiting insurer'}</div></div>
        <div className="card stat"><div className="label"><Building2 size={14} />Final bill</div><div className="value">{c.final_bill != null ? inr(c.final_bill) : '—'}</div><div className="sub">{c.final_bill != null ? 'Submitted at discharge' : 'At discharge'}</div></div>
        <div className="card stat"><div className="label"><FileCheck2 size={14} />Settled</div><div className="value" style={{ color: c.settled_amount != null ? 'var(--green)' : undefined }}>{c.settled_amount != null ? inr(c.settled_amount) : '—'}</div><div className="sub">{c.settled_amount != null ? 'Paid to hospital' : 'Not yet'}</div></div>
      </div>

      <div className="split">
        <div className="stack gap16">
          <Actions c={c} onDone={setC} />
          <Assessment a={c.assessment} role={user.role} />
          <div className="card">
            <div className="card-head"><h3>Activity</h3><span className="small muted">Every step is recorded</span></div>
            <div className="card-body">
              <ol className="events">{[...c.events].reverse().map((e, i) => (
                <li key={i}>
                  <div className="row between"><b>{e.action === 'document' ? 'Document uploaded' : e.status_label}</b><span className="faint small">{fmtTime(e.ts)}</span></div>
                  <div className="small muted"><UserRound size={12} /> {e.actor} · {ROLE_LABEL[e.role] || e.role}{e.amount != null && <> · {inr(e.amount)}</>}</div>
                  {e.note && <div className="small" style={{ marginTop: 2 }}>{e.note}</div>}
                </li>))}</ol>
            </div>
          </div>
        </div>
        <div className="stack gap16">
          <Documents c={c} onDone={setC} />
          <div className="card">
            <div className="card-head"><h3>Admission details</h3></div>
            <div className="card-body"><dl className="kv">
              <dt>Hospital</dt><dd><Link to={`/hospitals/${c.hospital_id}`}>{c.hospital_name}</Link></dd>
              <dt>Room</dt><dd style={{ textTransform: 'capitalize' }}>{req.room_category}</dd>
              <dt>Admission</dt><dd>{fmtDate(req.admission)}</dd>
              <dt>Patient age</dt><dd>{req.age}</dd>
              <dt>Accident</dt><dd>{req.accident ? 'Yes' : 'No'}</dd>
              <dt>Intimated</dt><dd>{fmtTime(c.created_at)}</dd>
            </dl>
            {c.recommendation_id && user.role !== 'insurer' && <Link className="small" to={`/results/${c.recommendation_id}`} style={{ display: 'inline-block', marginTop: 12 }}>Open the original recommendation</Link>}</div>
          </div>
          {c.sla.length > 0 && (
            <div className="card">
              <div className="card-head"><h3>Turnaround (IRDAI)</h3></div>
              <div className="card-body stack gap8">{c.sla.map((s, i) => <div key={i} className="row between small"><span>{s.stage === 'final_submitted' ? 'Discharge approval' : `Cashless decision ${c.sla.filter(x => x.stage === 'preauth_submitted').length > 1 && s.stage === 'preauth_submitted' ? `#${c.sla.slice(0, i + 1).filter(x => x.stage === 'preauth_submitted').length}` : ''}`}</span><SlaClock sla={s} compact /></div>)}</div>
            </div>)}
        </div>
      </div>
    </div>
  )
}
