import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { api } from './api'

const Ctx = createContext(null)

export function AppProvider({ children }) {
  const [user, setUser] = useState(null)
  const [meta, setMeta] = useState(null)
  const [ready, setReady] = useState(false)
  const [toast, setToast] = useState(null)
  const [presenter, setPresenterState] = useState(() => {
    try { return localStorage.getItem('presenter') === '1' } catch { return false }
  })
  const setPresenter = useCallback((on) => {
    setPresenterState(on)
    try { localStorage.setItem('presenter', on ? '1' : '0') } catch { /* storage blocked: keep it for this visit only */ }
  }, [])

  const notify = useCallback((msg, kind = 'info') => {
    setToast({ msg, kind })
    setTimeout(() => setToast(null), 3800)
  }, [])

  useEffect(() => {
    api('/api/meta').then(setMeta).catch(() => {})
    // The session cookie is httpOnly, so ask the server who is signed in.
    api('/api/auth/me').then(setUser).catch(() => setUser(null)).finally(() => setReady(true))
  }, [])

  const login = async (email, password) => {
    const r = await api('/api/auth/login', { method: 'POST', body: { email, password } })
    setUser(r.user)
  }
  const register = async (body) => {
    const r = await api('/api/auth/register', { method: 'POST', body })
    setUser(r.user)
  }
  const logout = () => {
    setUser(null)
    api('/api/auth/logout', { method: 'POST' }).catch(() => {})
  }

  return (
    <Ctx.Provider value={{ user, meta, ready, login, register, logout, notify, presenter, setPresenter }}>
      {children}
      {toast && <div className={`toast ${toast.kind === 'error' ? 'error' : ''}`}>{toast.msg}</div>}
    </Ctx.Provider>
  )
}

export const useApp = () => useContext(Ctx)
