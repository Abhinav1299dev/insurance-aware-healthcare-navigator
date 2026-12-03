import { useEffect, useState } from 'react'
import { CheckCircle2, CircleAlert, ShieldCheck, ThumbsDown, ThumbsUp, X, XCircle } from 'lucide-react'
import { api, inr, pct, titleCase } from '../api'
import { useApp } from '../context'
import { Cited, Loading, Verdict } from './ui'
import Guide from './Guide'

const FEATURE_LABEL = { cashless: 'Cashless network', affordability: 'Affordability', proximity: 'Distance', nabh: 'NABH accreditation', volume: 'Specialty volume', rating: 'Patient rating' }
const RULE_LABEL = { initial_waiting_period: 'Initial waiting period', specific_waiting_period: 'Procedure waiting period', ped_waiting_period: 'Pre-existing disease wait',
  permanent_exclusion: 'Permanent exclusions', network_cashless: 'Network / cashless', sum_insured_available: 'Sum insured available' }

export default function Explain({ rid, hid, onClose }) {
  const { notify } = useApp()
  const [d, setD] = useState(null)
  const [hl, setHl] = useState(null)
  const [sent, setSent] = useState(false)
  useEffect(() => { api(`/api/recommendations/${rid}/explain/${hid}`).then(setD).catch(e => notify(e.message, 'error')) }, [rid, hid, notify])
  useEffect(() => { const k = (e) => e.key === 'Escape' && onClose(); addEventListener('keydown', k); return () => removeEventListener('keydown', k) }, [onClose])

  const cite = (code) => { setHl(code); setTimeout(() => document.getElementById(`ev-${code}`)?.scrollIntoView({ behavior: 'smooth', block: 'center' }), 30) }
  const feedback = async (helpful) => {
    try {
      await api(`/api/recommendations/${rid}/feedback`, { method: 'POST', body: { hospital_id: hid, helpful } })
      setSent(true); notify('Thanks. Feedback is used when the ranker is retrained.')
    } catch (e) { notify(e.message, 'error') }
  }

  return (
    <div className="drawer-bg" onClick={onClose}>
      <div className="drawer" onClick={e => e.stopPropagation()}>
        <div className="drawer-head">
          {d ? <div><div className="muted small">Rank #{d.hospital.rank} · {d.hospital.area} · {d.hospital.distance_km} km</div><h2>{d.hospital.name}</h2></div> : <h2>Explanation</h2>}
          <button className="btn ghost sm" onClick={onClose}><X size={18} /></button>
        </div>
        {!d ? <Loading /> : <Body d={d} hl={hl} cite={cite} feedback={feedback} sent={sent} />}
      </div>
    </div>
  )
}

function Body({ d, hl, cite, feedback, sent }) {
  const h = d.hospital, c = h.cost
  const entries = Object.entries(h.contrib).sort((a, b) => Math.abs(b[1]) - Math.abs(a[1]))
  const max = Math.max(...entries.map(([, v]) => Math.abs(v)), 0.01)
  const roomCut = c.bill - c.after_proration
  const subCut = c.after_proration - c.after_sub_limit
  const dedCut = c.after_sub_limit - c.after_deductible
  const copayCut = c.after_deductible - c.claim
  return (
    <div className="drawer-body">
      <Guide page="explain" />
      <div className="card card-pad stack">
        <div className="row between"><div className="row"><Verdict v={h.verdict} />{h.nabh && <span className="chip blue">NABH</span>}</div>
          <div className="row small"><span className={`chip ${d.explanation.method === 'llm' ? 'blue' : 'gray'}`}>{d.explanation.method === 'llm' ? 'Written by Claude' : 'Grounded template'}</span>
            {d.validator.passed ? <span className="chip green"><ShieldCheck size={13} />Citations verified</span> : <span className="chip red">Validator flagged</span>}</div></div>
        <Cited text={d.explanation.text} onCite={cite} />
        {d.validator.problems?.length > 0 && <div className="banner warn small">LLM draft rejected: {d.validator.problems.join('; ')}. Showing the template version.</div>}
      </div>

      <div className="grid g2">
        <div className="card">
          <div className="card-head"><h3>What you pay</h3></div>
          <div className="card-body waterfall">
            <div className="line"><span>Estimated bill ({h.stay_days} days)</span><b className="num">{inr(c.bill)}</b></div>
            {roomCut > 0.5 && <div className="line"><span className="muted">Room-rent proration ({pct(c.proration_factor)} paid)</span><span className="num" style={{ color: 'var(--red)' }}>− {inr(roomCut)}</span></div>}
            {subCut > 0.5 && <div className="line"><span className="muted">Procedure sub-limit</span><span className="num" style={{ color: 'var(--red)' }}>− {inr(subCut)}</span></div>}
            {dedCut > 0.5 && <div className="line"><span className="muted">Deductible</span><span className="num" style={{ color: 'var(--red)' }}>− {inr(dedCut)}</span></div>}
            {copayCut > 0.5 && <div className="line"><span className="muted">Co-payment ({pct(c.copay_applied)})</span><span className="num" style={{ color: 'var(--red)' }}>− {inr(copayCut)}</span></div>}
            <div className="line"><span>Insurer pays</span><b className="num" style={{ color: 'var(--green)' }}>{inr(c.claim)}</b></div>
            <div className="line total"><span>You pay</span><span className="num">{inr(c.oop)}</span></div>
          </div>
        </div>
        <div className="card">
          <div className="card-head"><h3>Policy checks</h3></div>
          <div className="card-body stack gap8">
            {h.rules.map(x => (
              <div key={x.rule} className="row" style={{ alignItems: 'flex-start' }}>
                {x.passed ? <CheckCircle2 size={17} color="var(--green)" style={{ flex: 'none' }} /> : x.blocking ? <XCircle size={17} color="var(--red)" style={{ flex: 'none' }} /> : <CircleAlert size={17} color="var(--amber)" style={{ flex: 'none' }} />}
                <div style={{ flex: 1 }}><div style={{ fontWeight: 600, fontSize: 13 }}>{RULE_LABEL[x.rule] || titleCase(x.rule)}</div><div className="muted small">{x.reason}</div></div>
                {x.clause && <button className="cite" onClick={() => cite(x.clause)}>{x.clause}</button>}
              </div>))}
          </div>
        </div>
      </div>

      {h.room_options?.length > 1 && (
        <div className="card">
          <div className="card-head"><div><h3>What if you choose a different room?</h3><div className="muted small">Your policy pays room rent up to {inr(h.room_limit)} a day. Above that, room-linked charges are cut proportionately.</div></div></div>
          <table className="table">
            <thead><tr><th>Room</th><th style={{ textAlign: 'right' }}>Per day</th><th style={{ textAlign: 'right' }}>You pay</th><th style={{ textAlign: 'right' }}>Difference</th></tr></thead>
            <tbody>{h.room_options.map(o => {
              const diff = o.oop - c.oop
              return (
                <tr key={o.category} style={o.category === h.room_category ? { background: 'var(--primary-50)' } : null}>
                  <td style={{ fontWeight: 600 }}>{o.label}{o.category === h.room_category && <span className="faint small"> · your choice</span>}</td>
                  <td className="num" style={{ textAlign: 'right' }}>{inr(o.rent)} {o.within_limit ? <span className="chip green">within limit</span> : <span className="chip amber">over limit</span>}</td>
                  <td className="num" style={{ textAlign: 'right', fontWeight: 600 }}>{inr(o.oop)}</td>
                  <td className="num" style={{ textAlign: 'right', color: diff < -0.5 ? 'var(--green)' : diff > 0.5 ? 'var(--red)' : 'var(--muted)' }}>{Math.abs(diff) < 0.5 ? '—' : `${diff < 0 ? 'save ' : '+'}${inr(Math.abs(diff))}`}</td>
                </tr>)
            })}</tbody>
          </table>
        </div>
      )}

      <div className="card">
        <div className="card-head"><div><h3>Why it ranked here</h3><div className="muted small">TreeSHAP contributions from the ranking model. Score = base value + sum of contributions.</div></div></div>
        <div className="card-body stack gap8">
          {entries.map(([k, v]) => (
            <div key={k} className="shap">
              <span>{FEATURE_LABEL[k]}<span className="faint small"> · {k === 'cashless' || k === 'nabh' ? (h.features[k] ? 'yes' : 'no') : h.features[k].toFixed(2)}</span></span>
              <div className="shap-track"><i style={{ background: v >= 0 ? 'var(--green)' : 'var(--red)', left: v >= 0 ? '50%' : `${50 - (Math.abs(v) / max) * 50}%`, width: `${(Math.abs(v) / max) * 50}%` }} /></div>
              <span className="num small" style={{ textAlign: 'right', color: v >= 0 ? 'var(--green)' : 'var(--red)' }}>{v >= 0 ? '+' : ''}{v.toFixed(3)}</span>
            </div>))}
          <div className="row between small muted" style={{ borderTop: '1px solid var(--border)', paddingTop: 10, marginTop: 4 }}>
            <span>Base value {h.base.toFixed(3)}</span><b style={{ color: 'var(--text)' }}>Final score {h.score.toFixed(3)}</b></div>
        </div>
      </div>

      <div className="card">
        <div className="card-head"><div><h3>Evidence from your policy</h3><div className="muted small">Clauses retrieved by hybrid search (BM25 + dense, reciprocal rank fusion) and cited by the rules.</div></div></div>
        <div className="card-body stack gap8">
          {d.evidence.map(e => (
            <div key={e.code} id={`ev-${e.code}`} className={`clause ${hl === e.code ? 'hl' : ''}`}>
              <div className="row between"><div className="row"><span className="cite">{e.code}</span><b>{e.title}</b></div><span className="faint small">Page {e.page}</span></div>
              <p>{e.text}</p>
            </div>))}
        </div>
      </div>

      <div className="card card-pad row between">
        <span style={{ fontWeight: 500 }}>Was this recommendation helpful?</span>
        {sent ? <span className="chip green">Thanks for the feedback</span> : <div className="row">
          <button className="btn secondary sm" onClick={() => feedback(true)}><ThumbsUp size={14} />Yes</button>
          <button className="btn secondary sm" onClick={() => feedback(false)}><ThumbsDown size={14} />No</button></div>}
      </div>
    </div>
  )
}
