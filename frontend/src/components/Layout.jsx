import { NavLink, useLocation, useNavigate } from 'react-router-dom'
import { Building2, FileCheck2, FileText, History, Inbox, LayoutDashboard, LogOut, Search, Shield, Stethoscope } from 'lucide-react'
import { Menu, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useApp } from '../context'
import { PresenterToggle } from './Guide'
import Bell from './Bell'
import CommandPalette from './CommandPalette'
import { LangSelect, useT } from '../i18n'

export function Brand() {
  return (
    <div className="brand">
      <div className="brand-mark"><Stethoscope size={18} color="#fff" /></div>
      <div><b>CareNavigator</b><span>Insurance-aware care</span></div>
    </div>
  )
}

export default function Layout({ children }) {
  const { user, logout, meta } = useApp()
  const { t } = useT()
  const nav = useNavigate()
  const loc = useLocation()
  const [menu, setMenu] = useState(false)
  useEffect(() => { setMenu(false) }, [loc.pathname])
  const role = user.role
  const ROLE_NAME = { patient: 'Patient', staff: 'Hospital desk', insurer: 'Claims officer', admin: 'Administrator' }
  return (
    <div className={`shell ${menu ? 'menu-open' : ''}`}>
      {menu && <div className="nav-backdrop" onClick={() => setMenu(false)} aria-hidden="true" />}
      <aside className="sidebar">
        <button className="btn ghost sm nav-close" onClick={() => setMenu(false)} aria-label="Close menu"><X size={18} /></button>
        <Brand />
        <nav className="nav">
          <NavLink to="/" end><LayoutDashboard size={17} />{t(role === 'patient' ? 'Dashboard' : 'Home')}</NavLink>
          {role === 'patient' && <>
            <NavLink to="/find"><Search size={17} />{t('Find care')}</NavLink>
            <NavLink to="/policies"><FileText size={17} />{t('My policies')}</NavLink>
            <NavLink to="/claims"><FileCheck2 size={17} />{t('My claims')}</NavLink>
            <NavLink to="/history"><History size={17} />{t('History')}</NavLink>
            <NavLink to="/hospitals"><Building2 size={17} />{t('Hospitals')}</NavLink>
          </>}
          {role === 'staff' && <>
            <NavLink to="/claims"><Inbox size={17} />{t('Insurance desk')}</NavLink>
            <NavLink to="/hospitals"><Building2 size={17} />{t('Tariffs and packages')}</NavLink>
          </>}
          {role === 'insurer' && <>
            <NavLink to="/claims"><Inbox size={17} />{t('Claims queue')}</NavLink>
            <NavLink to="/hospitals"><Building2 size={17} />{t('Network hospitals')}</NavLink>
          </>}
          {role === 'admin' && <>
            <NavLink to="/claims"><FileCheck2 size={17} />{t('All claims')}</NavLink>
            <NavLink to="/hospitals"><Building2 size={17} />{t('Hospitals')}</NavLink>
            <div className="section">{t('Patient tools')}</div>
            <NavLink to="/find"><Search size={17} />{t('Find care')}</NavLink>
            <NavLink to="/policies"><FileText size={17} />{t('Policies')}</NavLink>
            <div className="section">{t('Operations')}</div><NavLink to="/admin"><Shield size={17} />{t('Admin console')}</NavLink>
          </>}
        </nav>
        <div className="sidebar-foot">
          <div>Ranker: {meta?.ranker === 'lightgbm' ? 'LightGBM LambdaRank' : 'linear utility'}</div>
          <div>Explanations: {meta?.llm ? 'Claude + validator' : 'grounded templates'}</div>
        </div>
      </aside>
      <div className="main">
        <header className="topbar">
          <button className="btn ghost sm nav-toggle" onClick={() => setMenu(true)} aria-label="Open menu"><Menu size={20} /></button>
          <button className="search-trigger" onClick={() => window.dispatchEvent(new Event('open-palette'))} aria-label="Open command palette">
            <Search size={15} /><span>Search pages, claims, hospitals…</span><kbd>Ctrl K</kbd>
          </button>
          <div className="row">
            {['patient', 'admin'].includes(role) && <LangSelect />}
            <PresenterToggle />
            <Bell />
            <div className="who" style={{ textAlign: 'right' }}>
              <div style={{ fontWeight: 600 }}>{user.name}</div>
              <div className="faint small">{t(ROLE_NAME[role] || role)}</div>
            </div>
            <div className="avatar">{user.name.split(' ').map(s => s[0]).slice(0, 2).join('')}</div>
            <button className="btn ghost sm" title={t('Sign out')} aria-label={t('Sign out')} onClick={() => { logout(); nav('/login') }}><LogOut size={16} /></button>
          </div>
        </header>
        <div className="content"><div key={loc.pathname} className="page-enter">{children}</div></div>
        <CommandPalette />
      </div>
    </div>
  )
}
