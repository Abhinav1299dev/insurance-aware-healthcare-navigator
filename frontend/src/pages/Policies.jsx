import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { FileText, Trash2, UploadCloud } from 'lucide-react'
import { api, fmtDate, inr } from '../api'
import { useApp } from '../context'
import Guide from '../components/Guide'
import { Empty, Loading } from '../components/ui'

export default function Policies() {
  const { notify } = useApp()
  const nav = useNavigate()
  const [list, setList] = useState(null)
  const [over, setOver] = useState(false)
  const [busy, setBusy] = useState(false)
  const input = useRef(null)
  const load = () => api('/api/policies').then(setList)
  useEffect(() => { load() }, [])

  const upload = async (file) => {
    if (!file) return
    if (!file.name.toLowerCase().endsWith('.pdf')) return notify('Please choose a PDF file', 'error')
    const form = new FormData(); form.append('file', file)
    setBusy(true)
    try {
      const p = await api('/api/policies', { method: 'POST', form })
      if (p.status === 'processed') { notify(`Extracted ${p.clauses.length} clauses from ${p.pages} pages`); nav(`/policies/${p.id}`) }
      else { notify(p.error || 'Could not read this policy', 'error'); load() }
    } catch (e) { notify(e.message, 'error') } finally { setBusy(false) }
  }
  const remove = async (p, e) => {
    e.stopPropagation()
    if (!confirm(`Delete "${p.name}" and its extracted data?`)) return
    await api(`/api/policies/${p.id}`, { method: 'DELETE' }); notify('Policy deleted'); load()
  }

  return (
    <div className="stack gap16">
      <Guide page="policies" />
      <div className="page-head"><div><h1>My policies</h1><p>Upload a policy wording PDF. We read it, split it into clauses and extract the coverage terms.</p></div></div>
      <div className={`dropzone ${over ? 'over' : ''}`} onClick={() => input.current?.click()}
        onDragOver={e => { e.preventDefault(); setOver(true) }} onDragLeave={() => setOver(false)}
        onDrop={e => { e.preventDefault(); setOver(false); upload(e.dataTransfer.files[0]) }}>
        <input ref={input} type="file" accept="application/pdf" hidden onChange={e => upload(e.target.files[0])} />
        {busy ? <><div className="spinner dark" style={{ margin: '0 auto 10px' }} /><b>Reading policy…</b><div className="muted small">Text extraction, clause segmentation and coverage extraction</div></>
          : <><div className="icon-tile" style={{ margin: '0 auto 10px', width: 46, height: 46 }}><UploadCloud size={22} /></div>
            <b>Drop your policy PDF here or click to browse</b><div className="muted small" style={{ marginTop: 4 }}>PDF up to 20 MB. Scanned pages use OCR when Tesseract is installed.</div></>}
      </div>
      <div className="card">
        {!list ? <Loading /> : list.length === 0 ? <Empty icon={FileText} title="No policies yet">Your uploaded policies will appear here.</Empty> : (
          <table className="table">
            <thead><tr><th>Policy</th><th>Insurer</th><th>Sum insured</th><th>Pages</th><th>Extraction</th><th>Status</th><th>Uploaded</th><th /></tr></thead>
            <tbody>{list.map(p => (
              <tr key={p.id} className="click" onClick={() => nav(`/policies/${p.id}`)}>
                <td><div className="row"><div className="icon-tile"><FileText size={16} /></div><div><div style={{ fontWeight: 600 }}>{p.name}</div><div className="faint small">{p.filename}</div></div></div></td>
                <td>{p.insurer || '—'}</td><td className="num">{inr(p.coverage?.sum_insured)}</td>
                <td className="num">{p.pages}</td>
                <td><span className={`chip ${p.extracted_by.includes('llm') ? 'blue' : 'gray'}`}>{p.extracted_by === 'llm+rules' ? 'LLM + rules' : 'Rule-based'}</span></td>
                <td>{p.status === 'processed' ? <span className="chip green">Processed</span> : p.status === 'failed' ? <span className="chip red" title={p.error}>Failed</span> : <span className="chip gray">{p.status}</span>}</td>
                <td className="muted">{fmtDate(p.created_at)}</td>
                <td><button className="btn ghost sm" onClick={e => remove(p, e)} title="Delete"><Trash2 size={15} /></button></td>
              </tr>))}</tbody>
          </table>
        )}
      </div>
    </div>
  )
}
