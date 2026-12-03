import { useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  Building2, CornerDownLeft, FileCheck2, FileText, GraduationCap, History, Inbox, Languages, LayoutDashboard, LogOut,
  Search, Shield,
} from 'lucide-react'
import { api } from '../api'
import { useApp } from '../context'
import { LANGS, useT } from '../i18n'

const PAGES = {
  patient: [['Dashboard', '/', LayoutDashboard], ['Find care', '/find', Search], ['My policies', '/policies', FileText], ['My claims', '/claims', FileCheck2], ['History', '/history', History], ['Hospitals', '/hospitals', Building2]],
  staff: [['Home', '/', LayoutDashboard], ['Insurance desk', '/claims', Inbox], ['Tariffs and packages', '/hospitals', Building2], ['Hospital analytics', '/admin', Shield]],
  insurer: [['Home', '/', LayoutDashboard], ['Claims queue', '/claims', Inbox], ['Network hospitals', '/hospitals', Building2]],
  admin: [['Home', '/', LayoutDashboard], ['All claims', '/claims', FileCheck2], ['Hospitals', '/hospitals', Building2], ['Find care', '/find', Search], ['Policies', '/policies', FileText], ['Admin console', '/admin', Shield]],
}

/** Ctrl+K (or ⌘K): jump to any page, claim or hospital, or switch language and presenter notes. */
export default function CommandPalette() {
  const { user, logout, presenter, setPresenter } = useApp()
  const { t, setLang } = useT()
  const nav = useNavigate()
  const [open, setOpen] = useState(false)
  const [q, setQ] = useState('')
  const [i, setI] = useState(0)
  const [extra, setExtra] = useState({ claims: [], hospitals: [] })
  const input = useRef(null)
  const list = useRef(null)
  const back = useRef(null)

  useEffect(() => {
    const key = (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); setOpen(o => !o) }
      if (e.key === 'Escape') setOpen(false)
    }
    const show = () => setOpen(true)
    window.addEventListener('keydown', key)
    window.addEventListener('open-palette', show)
    return () => { window.removeEventListener('keydown', key); window.removeEventListener('open-palette', show) }
  }, [])
  useEffect(() => {
    if (!open) { back.current?.focus?.(); return }
    back.current = document.activeElement
    setQ(''); setI(0)
    setTimeout(() => input.current?.focus(), 0)
    Promise.all([api('/api/claims').catch(() => []), api('/api/hospitals').catch(() => [])])
      .then(([claims, hospitals]) => setExtra({ claims, hospitals }))
  }, [open])

  const items = useMemo(() => {
    const all = [
      ...(PAGES[user.role] || []).map(([l, to, icon]) => ({ group: 'Go to', label: t(l), icon, run: () => nav(to) })),
      ...extra.claims.slice(0, 30).map(c => ({ group: 'Claims', label: `${c.number} · ${c.procedure_label}`, hint: `${c.hospital_name} · ${t(c.status_label)}`, icon: FileCheck2, run: () => nav(`/claims/${c.id}`) })),
      ...(Array.isArray(extra.hospitals) ? extra.hospitals : []).map(h => ({ group: 'Hospitals', label: h.name, hint: h.area, icon: Building2, run: () => nav(`/hospitals/${h.id}`) })),
      ...LANGS.map(([k, l]) => ({ group: 'Settings', label: `${t('Language')}: ${l}`, icon: Languages, run: () => setLang(k) })),
      { group: 'Settings', label: `Presenter notes: ${presenter ? 'turn off' : 'turn on'}`, icon: GraduationCap, run: () => setPresenter(!presenter) },
      { group: 'Settings', label: t('Sign out'), icon: LogOut, run: () => { logout(); nav('/login') } },
    ]
    const words = q.toLowerCase().split(/\s+/).filter(Boolean)
    return words.length ? all.filter(x => words.every(w => `${x.label} ${x.hint || ''} ${x.group}`.toLowerCase().includes(w))) : all.filter(x => x.group !== 'Hospitals')
  }, [q, extra, user.role, t, nav, setLang, presenter, setPresenter, logout])
  useEffect(() => { list.current?.querySelector('button.on')?.scrollIntoView({ block: 'nearest' }) }, [i, items])

  if (!open) return null
  const choose = (x) => { setOpen(false); x?.run() }
  const onKey = (e) => {
    if (e.key === 'ArrowDown') { e.preventDefault(); setI(v => Math.min(items.length - 1, v + 1)) }
    if (e.key === 'ArrowUp') { e.preventDefault(); setI(v => Math.max(0, v - 1)) }
    if (e.key === 'Enter') { e.preventDefault(); choose(items[i]) }
    if (e.key === 'Tab') e.preventDefault() // keep focus in the search box while the palette is open
  }
  let last = ''
  return (
    <div className="palette-back" onMouseDown={() => setOpen(false)}>
      <div className="palette" role="dialog" aria-label="Command palette" onMouseDown={e => e.stopPropagation()}>
        <div className="palette-input"><Search size={17} />
          <input ref={input} value={q} onChange={e => { setQ(e.target.value); setI(0) }} onKeyDown={onKey}
            placeholder="Search pages, claims, hospitals, settings…" aria-label="Search" />
          <kbd>Esc</kbd></div>
        <ul className="palette-list" ref={list}>
          {items.length === 0 && <li className="palette-empty">Nothing matches “{q}”</li>}
          {items.map((x, k) => {
            const head = x.group !== last ? x.group : null
            last = x.group
            const Icon = x.icon
            return [
              head && <li key={`h-${head}`} className="palette-group">{head}</li>,
              <li key={`${x.group}-${x.label}`}>
                <button className={k === i ? 'on' : ''} onMouseEnter={() => setI(k)} onClick={() => choose(x)}>
                  <Icon size={16} /><span>{x.label}{x.hint && <small>{x.hint}</small>}</span>{k === i && <CornerDownLeft size={14} className="faint" />}
                </button>
              </li>,
            ]
          })}
        </ul>
        <div className="palette-foot"><span><kbd>↑</kbd><kbd>↓</kbd> move</span><span><kbd>Enter</kbd> open</span><span><kbd>Ctrl</kbd><kbd>K</kbd> toggle</span></div>
      </div>
    </div>
  )
}
