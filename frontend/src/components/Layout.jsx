import { NavLink, useNavigate } from 'react-router-dom'
import { Building2, FileText, History, LayoutDashboard, LogOut, Search, Shield, Stethoscope } from 'lucide-react'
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
  const staff = ['staff', 'admin'].includes(user.role)
  return (
    <div className="shell">
      <aside className="sidebar">
        <Brand />
        <nav className="nav">
          <NavLink to="/" end><LayoutDashboard size={17} />Dashboard</NavLink>
          <NavLink to="/find"><Search size={17} />Find care</NavLink>
          <NavLink to="/policies"><FileText size={17} />My policies</NavLink>
          <NavLink to="/history"><History size={17} />History</NavLink>
          <NavLink to="/hospitals"><Building2 size={17} />Hospitals</NavLink>
          {staff && <><div className="section">Operations</div><NavLink to="/admin"><Shield size={17} />Admin console</NavLink></>}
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
              <div className="faint small" style={{ textTransform: 'capitalize' }}>{user.role}</div>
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
