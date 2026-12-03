import { useState } from 'react'
import { Link, Navigate, useNavigate } from 'react-router-dom'
import { BadgeIndianRupee, Building2, FileSearch, ListChecks, ShieldCheck, Stethoscope, UserRound, Wrench } from 'lucide-react'
import { useApp } from '../context'

// Demo accounts, one per role, each with what that role does (local development only).
const DEMO = [
  ['Patient', 'patient@navigator.local', 'Patient@12345', UserRound, 'Finds hospitals, starts and tracks claims'],
  ['Hospital desk', 'staff@navigator.local', 'Staff@12345', Building2, 'Sends pre-authorisations at Riverside'],
  ['Claims officer', 'claims@navigator.local', 'Insurer@12345', ShieldCheck, 'Decides claims for Suraksha Insurance'],
  ['Admin', 'admin@navigator.local', 'Admin@12345', Wrench, 'Runs the platform, model and audit log'],
]

export default function Login({ register }) {
  const { user, meta, login, register: doRegister } = useApp()
  const nav = useNavigate()
  const [f, setF] = useState({ name: '', email: '', password: '', age: '' })
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  if (user) return <Navigate to="/" replace />

  const submit = async (e) => {
    e.preventDefault(); setErr(''); setBusy(true)
    try {
      if (register) await doRegister({ name: f.name, email: f.email, password: f.password, age: f.age ? +f.age : null, city: 'Pune' })
      else await login(f.email, f.password)
      nav('/')
    } catch (ex) { setErr(ex.message) } finally { setBusy(false) }
  }
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  const demo = async (email, password) => {
    setErr(''); setBusy(true)
    try { await login(email, password); nav('/') } catch (ex) { setErr(ex.message) } finally { setBusy(false) }
  }

  return (
    <div className="auth">
      <div className="auth-side">
        <div className="row" style={{ gap: 10 }}>
          <div className="brand-mark"><Stethoscope size={18} color="#fff" /></div>
          <b style={{ fontSize: 16 }}>CareNavigator</b>
          <Link to="/welcome" className="small" style={{ marginLeft: 'auto', color: '#b8c3dc' }}>About CareNavigator</Link>
        </div>
        <h1>Know what your policy covers before you choose a hospital.</h1>
        <p>Upload your health insurance policy, tell us the treatment you need, and get hospitals ranked by
          what you will actually pay, with every reason traced to a clause in your policy.</p>
        <div className="auth-points">
          <div><FileSearch size={20} /><span>Reads the policy PDF and extracts waiting periods, room-rent limits, co-pay and sub-limits.</span></div>
          <div><BadgeIndianRupee size={20} /><span>Estimates your out-of-pocket cost at each hospital, step by step.</span></div>
          <div><ListChecks size={20} /><span>Explains each ranking with factor contributions and cited clauses.</span></div>
        </div>
        <div className="small" style={{ color: '#7f8bab' }}>Capstone project, Group P51 · MIT World Peace University, Pune</div>
      </div>
      <div className="auth-form">
        <form onSubmit={submit}>
          <div>
            <h1>{register ? 'Create your account' : 'Sign in'}</h1>
            <p className="muted" style={{ marginTop: 6 }}>{register ? 'It takes less than a minute.' : 'Welcome back. Enter your details to continue.'}</p>
          </div>
          {register && <label className="field">Full name<input className="input" required value={f.name} onChange={set('name')} /></label>}
          <label className="field">Email<input className="input" type="email" required value={f.email} onChange={set('email')} autoComplete="username" /></label>
          <label className="field">Password<input className="input" type="password" required minLength={register ? 8 : 1} value={f.password} onChange={set('password')} autoComplete={register ? 'new-password' : 'current-password'} />
            {register && <span className="hint">At least 8 characters</span>}</label>
          {register && <label className="field">Age<input className="input" type="number" min="0" max="120" value={f.age} onChange={set('age')} /></label>}
          {err && <div className="banner danger small">{err}</div>}
          <button className="btn lg" disabled={busy}>{busy ? <span className="spinner" /> : register ? 'Create account' : 'Sign in'}</button>
          <div className="muted small" style={{ textAlign: 'center' }}>
            {register ? <>Already have an account? <Link to="/login">Sign in</Link></> : <>New here? <Link to="/register">Create an account</Link></>}
          </div>
          {!register && meta?.demo_accounts && (
            <div className="demo">
              <div style={{ fontWeight: 600, marginBottom: 8 }}>Try it as any role (demo accounts, one click)</div>
              <div className="demo-grid">
                {DEMO.map(([r, e, p, Icon, what]) => (
                  <button key={e} type="button" className="demo-tile" disabled={busy} aria-label={`Sign in as ${r}`} onClick={() => demo(e, p)}>
                    <Icon size={17} /><b>{r}</b><span>{what}</span>
                  </button>
                ))}
              </div>
            </div>
          )}
        </form>
      </div>
    </div>
  )
}
