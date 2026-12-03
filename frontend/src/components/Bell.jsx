import { useCallback, useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { AlertTriangle, Bell as BellIcon, CheckCircle2, CircleDot, Info } from 'lucide-react'
import { api, fmtTime } from '../api'
import { useT } from '../i18n'

const ICON = { action: CircleDot, success: CheckCircle2, warning: AlertTriangle, info: Info }

/** Notification bell: claim events for this user, refreshed every 15 seconds. */
export default function Bell() {
  const { t } = useT()
  const nav = useNavigate()
  const [data, setData] = useState({ unread: 0, items: [] })
  const [open, setOpen] = useState(false)
  const box = useRef(null)
  const load = useCallback(() => api('/api/notifications').then(setData).catch(() => {}), [])
  useEffect(() => { load(); const id = setInterval(() => { if (!document.hidden) load() }, 15000); return () => clearInterval(id) }, [load])
  useEffect(() => {
    if (!open) return undefined
    const close = (e) => { if (box.current && !box.current.contains(e.target)) setOpen(false) }
    const esc = (e) => { if (e.key === 'Escape') setOpen(false) }
    document.addEventListener('mousedown', close)
    document.addEventListener('keydown', esc)
    return () => { document.removeEventListener('mousedown', close); document.removeEventListener('keydown', esc) }
  }, [open])
  const read = async (ids) => { await api('/api/notifications/read', { method: 'POST', body: { ids } }).catch(() => {}); load() }
  const go = (n) => { if (!n.read) read([n.id]); setOpen(false); if (n.link) nav(n.link) }

  return (
    <div className="bell" ref={box}>
      <button className="btn ghost sm bell-btn" aria-label={`${t('Notifications')} (${data.unread})`} aria-expanded={open} onClick={() => setOpen(!open)}>
        <BellIcon size={18} />{data.unread > 0 && <span className="bell-count">{data.unread > 9 ? '9+' : data.unread}</span>}
      </button>
      {open && (
        <div className="bell-menu card" role="menu">
          <div className="row between bell-head"><b>{t('Notifications')}</b>
            {data.unread > 0 && <button className="btn ghost sm" onClick={() => read(null)}>{t('Mark all read')}</button>}</div>
          {data.items.length ? (
            <ul>{data.items.map(n => {
              const Icon = ICON[n.kind] || Info
              return (
                <li key={n.id}>
                  <button className={`bell-item ${n.read ? '' : 'unread'} k-${n.kind}`} onClick={() => go(n)} role="menuitem">
                    <Icon size={16} />
                    <span><b>{n.title}</b><span className="small muted">{n.body}</span><span className="faint small">{fmtTime(n.created_at)}</span></span>
                  </button>
                </li>)
            })}</ul>
          ) : <div className="bell-empty"><b>{t('No notifications yet')}</b><div className="small muted">{t('Updates on your claims appear here.')}</div></div>}
        </div>
      )}
    </div>
  )
}
