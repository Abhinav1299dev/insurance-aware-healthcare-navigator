import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft, Download, MessageSquareText, Pencil, RefreshCw, Save, Search, X } from 'lucide-react'
import { api, fmtDate, inr, pct, titleCase } from '../api'
import { useApp } from '../context'
import { Confidence, Loading } from '../components/ui'
import Guide from '../components/Guide'
import CoverTimeline from '../components/CoverTimeline'
import HealthCard from '../components/HealthCard'

const FIELDS = [
  ['insurer', 'Insurer', 'text'], ['plan_name', 'Plan name', 'text'], ['policy_start', 'Cover start date', 'date'],
  ['sum_insured', 'Sum insured', 'money'], ['si_used', 'Sum insured already used', 'money'],
  ['room_rent_pct', 'Room rent limit (fraction of SI per day)', 'frac'], ['room_rent_cap', 'Room rent cap per day', 'money'],
  ['icu_pct', 'ICU limit (fraction of SI per day)', 'frac'], ['copay_pct', 'Co-payment', 'frac'],
  ['copay_min_age', 'Co-pay applies above age', 'int'], ['deductible', 'Deductible per claim', 'money'],
  ['initial_wait_days', 'Initial waiting period (days)', 'int'], ['ped_wait_months', 'Pre-existing disease wait (months)', 'int'],
  ['specific_waits', 'Specific waiting periods', 'map-months'], ['sub_limits', 'Sub-limits', 'map-money'],
  ['exclusions', 'Permanent exclusions', 'list'],
]
const EDITABLE = new Set(['insurer', 'plan_name', 'policy_start', 'sum_insured', 'si_used', 'room_rent_pct', 'copay_pct', 'copay_min_age', 'deductible', 'initial_wait_days', 'ped_wait_months'])

function show(v, type) {
  if (v == null || v === '') return <span className="faint">Not stated</span>
  if (type === 'money') return inr(v)
  if (type === 'frac') return pct(v, v < 0.1 ? 1 : 0)
  if (type === 'date') return fmtDate(v)
  if (type === 'map-months') return Object.keys(v).length ? <div className="row wrap gap4">{Object.entries(v).map(([k, m]) => <span key={k} className="chip gray">{titleCase(k)}: {m} mo</span>)}</div> : <span className="faint">None</span>
  if (type === 'map-money') return Object.keys(v).length ? <div className="row wrap gap4">{Object.entries(v).map(([k, m]) => <span key={k} className="chip gray">{titleCase(k)}: {inr(m)}</span>)}</div> : <span className="faint">None</span>
  if (type === 'list') return v.length ? <div className="row wrap gap4">{v.map(k => <span key={k} className="chip red">{titleCase(k)}</span>)}</div> : <span className="faint">None</span>
  return String(v)
}

export default function PolicyDetail() {
  const { id } = useParams()
  const { notify } = useApp()
  const [p, setP] = useState(null)
  const [tab, setTab] = useState('coverage')
  const [edit, setEdit] = useState(null)
  const [hl, setHl] = useState(null)
  const [filter, setFilter] = useState('')
  const [q, setQ] = useState('Is knee replacement covered and after how long?')
  const [ans, setAns] = useState(null)
  useEffect(() => { api(`/api/policies/${id}`).then(setP) }, [id])
  if (!p) return <Loading />
  const cov = p.coverage || {}, conf = p.confidence || {}, ev = conf._evidence || {}

  const openClause = (code) => { setTab('clauses'); setHl(code); setTimeout(() => document.getElementById(`cl-${code}`)?.scrollIntoView({ behavior: 'smooth', block: 'center' }), 50) }
  const save = async () => {
    const body = {}
    for (const [k, , t] of FIELDS) {
      if (!EDITABLE.has(k) || edit[k] === undefined) continue
      const v = edit[k]
      if (v === '' || v == null) continue
      body[k] = ['money', 'int'].includes(t) ? Number(v) : t === 'frac' ? Number(v) : v
    }
    try { setP(await api(`/api/policies/${id}/coverage`, { method: 'PATCH', body })); setEdit(null); notify('Coverage updated. Edited fields are marked as confirmed by you.') }
    catch (e) { notify(e.message, 'error') }
  }
  const download = async () => {
    const res = await api(`/api/policies/${id}/file`, { raw: true })
    const url = URL.createObjectURL(await res.blob()); const a = document.createElement('a'); a.href = url; a.download = p.filename; a.click(); URL.revokeObjectURL(url)
  }
  const reprocess = async () => { setP(await api(`/api/policies/${id}/reprocess`, { method: 'POST' })); notify('Policy re-processed') }
  const ask = async (e) => { e?.preventDefault(); setAns(await api(`/api/policies/${id}/search?q=${encodeURIComponent(q)}`)) }
  const clauses = p.clauses.filter(c => !filter || (c.title + c.text + c.code).toLowerCase().includes(filter.toLowerCase()))

  return (
    <div className="stack gap16">
      <Link to="/policies" className="row small" style={{ gap: 6 }}><ArrowLeft size={15} />All policies</Link>
      <Guide page="policies" />
      <div className="page-head">
        <div>
          <div className="muted small">{p.insurer || 'Insurer not detected'}</div>
          <h1>{p.name}</h1>
          <div className="row wrap" style={{ marginTop: 8 }}>
            {p.status === 'processed' ? <span className="chip green">Processed</span> : <span className="chip red">{p.status}</span>}
            <span className="chip gray">{p.pages} pages · {p.clauses.length} clauses</span>
            {p.ocr_pages > 0 && <span className="chip amber">{p.ocr_pages} pages via OCR</span>}
            <span className={`chip ${p.extracted_by.includes('llm') ? 'blue' : 'gray'}`}>{p.extracted_by === 'llm+rules' ? 'Claude + rule extractor' : 'Rule extractor'}</span>
          </div>
        </div>
        <div className="row">
          <button className="btn secondary" onClick={reprocess}><RefreshCw size={15} />Re-process</button>
          <button className="btn secondary" onClick={download}><Download size={15} />PDF</button>
        </div>
      </div>
      {p.error && <div className="banner danger">{p.error}</div>}

      <div className="tabs">
        {[['coverage', 'Extracted coverage'], ['timeline', 'When am I covered?'], ['card', 'E-health card'], ['clauses', 'Clauses'], ['ask', 'Ask your policy']].map(([k, l]) => <button key={k} className={tab === k ? 'on' : ''} onClick={() => setTab(k)}>{l}</button>)}
      </div>

      {tab === 'card' && (p.status === 'processed' ? <HealthCard policyId={p.id} /> : <div className="card card-pad muted">Process the policy first.</div>)}

      {tab === 'timeline' && (
        <div className="card">
          <div className="card-head"><div><h2>When is each treatment covered?</h2><div className="muted small">Computed by the same rules engine that checks eligibility for a hospital search.</div></div></div>
          <div className="card-body">{p.status === 'processed' ? <CoverTimeline policyId={p.id} /> : <span className="muted">Process the policy first.</span>}</div>
        </div>
      )}

      {tab === 'coverage' && (
        <div className="card">
          <div className="card-head">
            <div><h2>Coverage record</h2><div className="muted small">Each value shows how confident the extractor is and the clause it came from. Correct anything that looks wrong.</div></div>
            {edit ? <div className="row"><button className="btn ghost" onClick={() => setEdit(null)}><X size={15} />Cancel</button><button className="btn" onClick={save}><Save size={15} />Save</button></div>
              : <button className="btn secondary" onClick={() => setEdit({})}><Pencil size={15} />Review and correct</button>}
          </div>
          <table className="table">
            <thead><tr><th style={{ width: '30%' }}>Field</th><th>Value</th><th style={{ width: 150 }}>Confidence</th><th style={{ width: 110 }}>Source</th></tr></thead>
            <tbody>{FIELDS.filter(([k]) => k in cov || EDITABLE.has(k)).map(([k, label, type]) => (
              <tr key={k}>
                <td style={{ fontWeight: 500 }}>{label}</td>
                <td>{edit && EDITABLE.has(k)
                  ? <input className="input" style={{ height: 34, maxWidth: 260 }} type={type === 'date' ? 'date' : ['text'].includes(type) ? 'text' : 'number'} step={type === 'frac' ? '0.005' : '1'}
                      placeholder={cov[k] ?? ''} value={edit[k] ?? ''} onChange={e => setEdit({ ...edit, [k]: e.target.value })} />
                  : show(cov[k], type)}</td>
                <td><Confidence value={conf[k]} /></td>
                <td>{ev[k] === 'user' ? <span className="chip green">You</span> : ev[k] && ev[k] !== 'Schedule' ? <button className="cite" onClick={() => openClause(ev[k])}>{ev[k]}</button> : <span className="faint small">{ev[k] || 'default'}</span>}</td>
              </tr>))}</tbody>
          </table>
        </div>
      )}

      {tab === 'clauses' && (
        <div className="stack">
          <div className="row"><div style={{ position: 'relative', flex: 1, maxWidth: 380 }}>
            <Search size={15} style={{ position: 'absolute', left: 12, top: 12, color: 'var(--faint)' }} />
            <input className="input" style={{ paddingLeft: 34 }} placeholder="Filter clauses" value={filter} onChange={e => setFilter(e.target.value)} /></div>
            <span className="muted small">{clauses.length} of {p.clauses.length}</span></div>
          {clauses.map(c => (
            <div key={c.id} id={`cl-${c.code}`} className={`clause ${hl === c.code ? 'hl' : ''}`}>
              <div className="row between"><div className="row"><span className="cite">{c.code}</span><b>{c.title}</b></div>
                <div className="row"><span className="chip gray">{titleCase(c.category)}</span><span className="faint small">Page {c.page}</span></div></div>
              <p>{c.text}</p>
            </div>))}
        </div>
      )}

      {tab === 'ask' && (
        <div className="card card-pad stack">
          <form onSubmit={ask} className="row">
            <div style={{ position: 'relative', flex: 1 }}><MessageSquareText size={16} style={{ position: 'absolute', left: 12, top: 12, color: 'var(--faint)' }} />
              <input className="input" style={{ paddingLeft: 36 }} value={q} onChange={e => setQ(e.target.value)} /></div>
            <button className="btn"><Search size={15} />Search policy</button>
          </form>
          <div className="row wrap gap8">{['What is the room rent limit?', 'Is cosmetic surgery covered?', 'How long is the pre-existing disease wait?', 'How do cashless claims work?'].map(s =>
            <button key={s} className="btn secondary sm" onClick={() => { setQ(s); api(`/api/policies/${id}/search?q=${encodeURIComponent(s)}`).then(setAns) }}>{s}</button>)}</div>
          {ans && <>
            <div className="muted small">Hybrid retrieval: {ans.backend}. Top {ans.results.length} clauses.</div>
            {ans.results.map((r, i) => (
              <div key={r.code} className="clause">
                <div className="row between"><div className="row"><b className="muted">#{i + 1}</b><span className="cite">{r.code}</span><b>{r.title}</b></div>
                  <div className="row small faint num"><span>BM25 rank {r.bm25_rank}</span>·<span>Dense rank {r.dense_rank}</span>·<span>RRF {r.score.toFixed(4)}</span>·<span>p.{r.page}</span></div></div>
                <p>{r.text}</p>
              </div>))}
          </>}
        </div>
      )}
    </div>
  )
}
