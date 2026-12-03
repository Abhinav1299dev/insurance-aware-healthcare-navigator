import { useEffect, useState } from 'react'
import Guide from '../components/Guide'
import { useNavigate } from 'react-router-dom'
import { History as HistoryIcon } from 'lucide-react'
import { api, fmtDate, fmtTime, inr } from '../api'
import { Empty, Loading } from '../components/ui'

export default function History() {
  const nav = useNavigate()
  const [rows, setRows] = useState(null)
  useEffect(() => { api('/api/recommendations').then(setRows) }, [])
  return (
    <div className="stack gap16">
      <Guide page="history" />
      <div className="page-head"><div><h1>History</h1><p>Your previous searches. Open one to see the ranking and explanations again.</p></div></div>
      <div className="card">
        {!rows ? <Loading /> : !rows.length ? <Empty icon={HistoryIcon} title="Nothing here yet">Searches you run will be listed here.</Empty> : (
          <table className="table">
            <thead><tr><th>Searched</th><th>Treatment</th><th>Admission</th><th>Eligible</th><th>Top hospital</th><th style={{ textAlign: 'right' }}>You pay at top pick</th></tr></thead>
            <tbody>{rows.map(h => (
              <tr key={h.id} className="click" onClick={() => nav(`/results/${h.id}`)}>
                <td className="muted">{fmtTime(h.created_at)}</td><td style={{ fontWeight: 600 }}>{h.procedure_label}</td><td>{fmtDate(h.admission)}</td>
                <td>{h.count ? <span className="chip green">{h.count} hospitals</span> : <span className="chip red">Not covered</span>}</td>
                <td>{h.top || '—'}</td><td className="num" style={{ textAlign: 'right', fontWeight: 600 }}>{h.top_oop != null ? inr(h.top_oop) : '—'}</td>
              </tr>))}</tbody>
          </table>
        )}
      </div>
    </div>
  )
}
