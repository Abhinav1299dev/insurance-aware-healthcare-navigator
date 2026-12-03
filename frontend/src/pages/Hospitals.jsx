import { Fragment, useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { Building2, Pencil, Search, Star, X } from 'lucide-react'
import { api, inr, titleCase } from '../api'
import { useApp } from '../context'
import Guide from '../components/Guide'
import { Empty, HospitalMap, Loading } from '../components/ui'

export default function Hospitals() {
  const { user, meta, notify } = useApp()
  const [list, setList] = useState(null)
  const [q, setQ] = useState('')
  const [spec, setSpec] = useState('')
  const [nabh, setNabh] = useState(false)
  const [sel, setSel] = useState(null)
  const [edit, setEdit] = useState(null)
  const staff = ['staff', 'admin'].includes(user.role)
  const load = () => api('/api/hospitals').then(setList)
  useEffect(() => { load() }, [])
  const specs = useMemo(() => [...new Set((list || []).flatMap(h => Object.keys(h.specialties)))].sort(), [list])
  const rows = useMemo(() => (list || []).filter(h => (!q || (h.name + h.area).toLowerCase().includes(q.toLowerCase())) && (!spec || spec in h.specialties) && (!nabh || h.nabh)), [list, q, spec, nabh])
  const points = useMemo(() => rows.map((h, i) => ({ ...h, rank: i + 1, cashless: true })), [rows])

  const save = async () => {
    try { await api(`/api/hospitals/${edit.id}`, { method: 'PUT', body: edit }); notify('Hospital saved'); setEdit(null); load() }
    catch (e) { notify(e.message, 'error') }
  }

  return (
    <div className="stack gap16">
      <Guide page="hospitals" />
      <div className="page-head"><div><h1>Hospitals</h1><p>Directory of hospitals with procedure packages, room tariffs and insurer tie-ups (demo data, Pune).</p></div></div>
      <div className="card card-pad row wrap">
        <div style={{ position: 'relative', flex: 1, minWidth: 220 }}><Search size={15} style={{ position: 'absolute', left: 12, top: 12, color: 'var(--faint)' }} />
          <input className="input" style={{ paddingLeft: 34 }} placeholder="Search by name or area" value={q} onChange={e => setQ(e.target.value)} /></div>
        <select className="input" style={{ width: 200 }} value={spec} onChange={e => setSpec(e.target.value)}><option value="">All specialties</option>{specs.map(s => <option key={s} value={s}>{titleCase(s)}</option>)}</select>
        <label className="check"><input type="checkbox" checked={nabh} onChange={e => setNabh(e.target.checked)} />NABH only</label>
      </div>
      {!list ? <Loading /> : (
        <div className="split">
          <div className="card">
            {!rows.length ? <Empty icon={Building2} title="No hospitals match" /> : (
              <table className="table">
                <thead><tr><th>Hospital</th><th>Area</th><th>Rating</th><th>Twin room / day</th><th>Specialties</th>{staff && <th />}</tr></thead>
                <tbody>{rows.map(h => (
                  <tr key={h.id} className="click" onClick={() => setSel(h)} style={sel?.id === h.id ? { background: 'var(--primary-50)' } : null}>
                    <td><div style={{ fontWeight: 600 }}>{h.name}</div><div className="row gap4" style={{ marginTop: 3 }}>{h.nabh && <span className="chip blue">NABH</span>}<span className="faint small">{h.beds} beds</span></div></td>
                    <td>{h.area}</td><td><span className="row" style={{ gap: 4 }}><Star size={13} color="var(--amber)" />{h.rating.toFixed(1)}</span></td>
                    <td className="num">{inr(h.rooms.twin)}</td>
                    <td className="small muted">{Object.keys(h.specialties).map(titleCase).join(', ')}</td>
                    {staff && <td><button className="btn ghost sm" onClick={e => { e.stopPropagation(); setEdit(structuredClone(h)) }}><Pencil size={14} /></button></td>}
                  </tr>))}</tbody>
              </table>)}
          </div>
          <div className="stack">
            <HospitalMap points={points} height={300} />
            {sel && (
              <div className="card">
                <div className="card-head"><h3>{sel.name}</h3><div className="row" style={{ gap: 6 }}><Link className="btn sm" to={`/hospitals/${sel.id}`}>Full profile</Link><button className="btn ghost sm" onClick={() => setSel(null)}><X size={15} /></button></div></div>
                <div className="card-body stack">
                  <div className="small muted">{sel.area}, {sel.city} · {sel.phone}</div>
                  <div><div className="small" style={{ fontWeight: 600, marginBottom: 6 }}>Cashless tie-ups</div><div className="row wrap gap4">{sel.networks.length ? sel.networks.map(n => <span key={n} className="chip green">{n}</span>) : <span className="faint small">None</span>}</div></div>
                  <div><div className="small" style={{ fontWeight: 600, marginBottom: 6 }}>Room tariffs</div><dl className="kv">{Object.entries(sel.rooms).map(([k, v]) => <Fragment key={k}><dt>{titleCase(k)}</dt><dd>{inr(v)}/day</dd></Fragment>)}</dl></div>
                  <div><div className="small" style={{ fontWeight: 600, marginBottom: 6 }}>Procedure packages</div><dl className="kv">{Object.entries(sel.packages).map(([k, v]) => <Fragment key={k}><dt>{meta?.procedures.find(p => p.id === k)?.label || titleCase(k)}</dt><dd>{inr(v.package)}</dd></Fragment>)}</dl></div>
                </div>
              </div>)}
          </div>
        </div>
      )}
      {edit && (
        <div className="modal" onClick={() => setEdit(null)}>
          <div className="card" onClick={e => e.stopPropagation()}>
            <div className="card-head"><h2>Edit {edit.name}</h2><button className="btn ghost sm" onClick={() => setEdit(null)}><X size={16} /></button></div>
            <div className="card-body form-grid">
              <label className="field full">Name<input className="input" value={edit.name} onChange={e => setEdit({ ...edit, name: e.target.value })} /></label>
              <label className="field">Rating<input className="input" type="number" step="0.1" min="0" max="5" value={edit.rating} onChange={e => setEdit({ ...edit, rating: +e.target.value })} /></label>
              <label className="field">Beds<input className="input" type="number" value={edit.beds} onChange={e => setEdit({ ...edit, beds: +e.target.value })} /></label>
              {Object.keys(edit.rooms).map(k => <label key={k} className="field">{titleCase(k)} room / day<input className="input" type="number" value={edit.rooms[k]} onChange={e => setEdit({ ...edit, rooms: { ...edit.rooms, [k]: +e.target.value } })} /></label>)}
              <label className="check" style={{ alignSelf: 'end', height: 40 }}><input type="checkbox" checked={edit.nabh} onChange={e => setEdit({ ...edit, nabh: e.target.checked })} />NABH accredited</label>
              {Object.keys(edit.packages).map(k => <label key={k} className="field">{titleCase(k)} package<input className="input" type="number" value={edit.packages[k].package} onChange={e => setEdit({ ...edit, packages: { ...edit.packages, [k]: { ...edit.packages[k], package: +e.target.value } } })} /></label>)}
              <label className="field full">Cashless tie-ups (one insurer per line)<textarea className="input" rows={3} value={edit.networks.join('\n')} onChange={e => setEdit({ ...edit, networks: e.target.value.split('\n').map(s => s.trim()).filter(Boolean) })} /></label>
            </div>
            <div className="card-head" style={{ borderTop: '1px solid var(--border)', borderBottom: 0, justifyContent: 'flex-end' }}>
              <button className="btn secondary" onClick={() => setEdit(null)}>Cancel</button><button className="btn" onClick={save}>Save changes</button></div>
          </div>
        </div>
      )}
    </div>
  )
}
