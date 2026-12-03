import { NavLink, useNavigate } from 'react-router-dom'
import { Building2, FileCheck2, FileText, History, Inbox, LayoutDashboard, LogOut, Search, Shield, Stethoscope } from 'lucide-react'
import { useApp } from '../context'
import { PresenterToggle } from './Guide'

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
  const nav = useNavigate()
  const role = user.role
  const ROLE_NAME = { patient: 'Patient', staff: 'Hospital desk', insurer: 'Claims officer', admin: 'Administrator' }
  return (
    <div className="shell">
      <aside className="sidebar">
        <Brand />
        <nav className="nav">
          <NavLink to="/" end><LayoutDashboard size={17} />{role === 'patient' ? 'Dashboard' : 'Home'}</NavLink>
          {role === 'patient' && <>
            <NavLink to="/find"><Search size={17} />Find care</NavLink>
            <NavLink to="/policies"><FileText size={17} />My policies</NavLink>
            <NavLink to="/claims"><FileCheck2 size={17} />My claims</NavLink>
            <NavLink to="/history"><History size={17} />History</NavLink>
            <NavLink to="/hospitals"><Building2 size={17} />Hospitals</NavLink>
          </>}
          {role === 'staff' && <>
            <NavLink to="/claims"><Inbox size={17} />Insurance desk</NavLink>
            <NavLink to="/hospitals"><Building2 size={17} />Tariffs and packages</NavLink>
            <div className="section">Operations</div><NavLink to="/admin"><Shield size={17} />Hospital analytics</NavLink>
          </>}
          {role === 'insurer' && <>
            <NavLink to="/claims"><Inbox size={17} />Claims queue</NavLink>
            <NavLink to="/hospitals"><Building2 size={17} />Network hospitals</NavLink>
          </>}
          {role === 'admin' && <>
            <NavLink to="/claims"><FileCheck2 size={17} />All claims</NavLink>
            <NavLink to="/hospitals"><Building2 size={17} />Hospitals</NavLink>
            <div className="section">Patient tools</div>
            <NavLink to="/find"><Search size={17} />Find care</NavLink>
            <NavLink to="/policies"><FileText size={17} />Policies</NavLink>
            <div className="section">Operations</div><NavLink to="/admin"><Shield size={17} />Admin console</NavLink>
          </>}
        </nav>
        <div className="sidebar-foot">
          <div>Ranker: {meta?.ranker === 'lightgbm' ? 'LightGBM LambdaRank' : 'linear utility'}</div>
          <div>Explanations: {meta?.llm ? 'Claude + validator' : 'grounded templates'}</div>
        </div>
      </aside>
      <div className="main">
        <header className="topbar">
          <div className="muted small topbar-title">Group P51 · Explainable AI for Insurance-Aware Healthcare Navigation</div>
          <div className="row">
            <PresenterToggle />
            <div style={{ textAlign: 'right' }}>
              <div style={{ fontWeight: 600 }}>{user.name}</div>
              <div className="faint small">{ROLE_NAME[role] || role}</div>
            </div>
            <div className="avatar">{user.name.split(' ').map(s => s[0]).slice(0, 2).join('')}</div>
            <button className="btn ghost sm" title="Sign out" onClick={() => { logout(); nav('/login') }}><LogOut size={16} /></button>
          </div>
        </header>
        <div className="content">{children}</div>
      </div>
    </div>
  )
}
