import { useEffect, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { ArrowRight, Info } from 'lucide-react'
import { api } from '../api'
import { useApp } from '../context'
import { Empty, Loading } from '../components/ui'
import Guide from '../components/Guide'

const PEDS = ['diabetes', 'hypertension', 'asthma', 'thyroid', 'heart disease', 'arthritis']

export default function FindCare() {
  const { user, meta, notify } = useApp()
  const nav = useNavigate()
  const [params] = useSearchParams()
  const [policies, setPolicies] = useState(null)
  const [busy, setBusy] = useState(false)
  const d = new Date(); d.setDate(d.getDate() + 45)
  const [f, setF] = useState({
    policy_id: '', procedure: params.get('procedure') || 'knee_replacement', admission: d.toISOString().slice(0, 10), age: user.age || 40,
    area: user.city === 'Pune' ? 'Kothrud' : 'Kothrud', room_category: 'twin', budget: 100000, declared_ped: [],
    ped_related: false, accident: false, max_distance_km: 25, nabh_only: false,
  })
  useEffect(() => {
    api('/api/policies').then(ps => { const ok = ps.filter(p => p.status === 'processed'); setPolicies(ok); if (ok[0]) setF(x => ({ ...x, policy_id: ok.find(p => String(p.id) === params.get('policy'))?.id || ok.find(p => p.name.includes('Suraksha'))?.id || ok[0].id })) })
  }, [params])
  if (!policies || !meta) return <Loading />
  if (!policies.length) return <Empty title="Upload a policy first">We need your policy to check coverage. <a href="/policies">Go to My policies</a></Empty>

  const set = (k, num) => (e) => setF({ ...f, [k]: e.target.type === 'checkbox' ? e.target.checked : num ? Number(e.target.value) : e.target.value })
  const submit = async (e) => {
    e.preventDefault(); setBusy(true)
    try { const r = await api('/api/recommendations', { method: 'POST', body: { ...f, policy_id: Number(f.policy_id) } }); nav(`/results/${r.id}`) }
    catch (ex) { notify(ex.message, 'error') } finally { setBusy(false) }
  }
  const togglePed = (p) => setF({ ...f, declared_ped: f.declared_ped.includes(p) ? f.declared_ped.filter(x => x !== p) : [...f.declared_ped, p] })

  return (
    <div className="stack gap16" style={{ maxWidth: 920 }}>
      <Guide page="find" />
      <div className="page-head"><div><h1>Find care</h1><p>Describe the treatment. We check your policy rules, estimate what you pay at each hospital and rank them.</p></div></div>
      <form onSubmit={submit} className="stack gap16">
        <div className="card">
          <div className="card-head"><h2>Treatment</h2></div>
          <div className="card-body form-grid">
            <label className="field">Policy<select className="input" value={f.policy_id} onChange={set('policy_id')}>{policies.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
            <label className="field">Procedure<select className="input" value={f.procedure} onChange={set('procedure')}>{meta.procedures.map(p => <option key={p.id} value={p.id}>{p.label}</option>)}</select></label>
            <label className="field">Planned admission date<input className="input" type="date" required value={f.admission} onChange={set('admission')} /></label>
            <label className="field">Patient age<input className="input" type="number" min="0" max="120" required value={f.age} onChange={set('age', true)} /></label>
            <div className="full row wrap gap16">
              <label className="check"><input type="checkbox" checked={f.accident} onChange={set('accident')} />Treatment is due to an accident</label>
              <label className="check"><input type="checkbox" checked={f.ped_related} onChange={set('ped_related')} />Related to a pre-existing condition</label>
            </div>
            {f.ped_related && <div className="full"><div className="field" style={{ marginBottom: 8 }}>Declared pre-existing conditions</div>
              <div className="row wrap gap8">{PEDS.map(p => <button type="button" key={p} className={`btn sm ${f.declared_ped.includes(p) ? '' : 'secondary'}`} onClick={() => togglePed(p)}>{p}</button>)}</div></div>}
          </div>
        </div>
        <div className="card">
          <div className="card-head"><h2>Preferences</h2></div>
          <div className="card-body form-grid">
            <label className="field">Your location<select className="input" value={f.area} onChange={set('area')}>{meta.areas.map(a => <option key={a} value={a}>{a}, Pune</option>)}</select></label>
            <label className="field">Search radius<select className="input" value={f.max_distance_km} onChange={set('max_distance_km', true)}>{[5, 10, 15, 25, 40].map(k => <option key={k} value={k}>Within {k} km</option>)}</select></label>
            <div className="field full">Room type
              <div className="seg" style={{ alignSelf: 'flex-start' }}>{meta.rooms.map(r => <button type="button" key={r.id} className={f.room_category === r.id ? 'on' : ''} onClick={() => setF({ ...f, room_category: r.id })}>{r.label}</button>)}</div>
              <span className="hint">Rooms above your policy’s daily limit reduce what the insurer pays on room-linked charges.</span></div>
            <label className="field">Out-of-pocket budget<input className="input" type="number" min="0" step="5000" value={f.budget} onChange={set('budget', true)} /><span className="hint">Used to score affordability</span></label>
            <label className="check" style={{ alignSelf: 'end', height: 40 }}><input type="checkbox" checked={f.nabh_only} onChange={set('nabh_only')} />NABH-accredited hospitals only</label>
          </div>
        </div>
        <div className="banner info small"><Info size={16} style={{ flex: 'none', marginTop: 1 }} />Hospital packages and room rents are illustrative demo data. Estimates follow your policy’s rules; the final claim is decided by the insurer.</div>
        <div><button className="btn lg" disabled={busy}>{busy ? <span className="spinner" /> : <>Rank hospitals<ArrowRight size={16} /></>}</button></div>
      </form>
    </div>
  )
}
