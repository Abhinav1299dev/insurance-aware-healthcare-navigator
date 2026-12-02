import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { api, getToken, setToken } from './api'

const Ctx = createContext(null)

export function AppProvider({ children }) {
  const [user, setUser] = useState(null)
  const [meta, setMeta] = useState(null)
  const [ready, setReady] = useState(false)
  const [toast, setToast] = useState(null)

  const notify = useCallback((msg, kind = 'info') => {
    setToast({ msg, kind })
    setTimeout(() => setToast(null), 3800)
  }, [])

  useEffect(() => {
    api('/api/meta').then(setMeta).catch(() => {})
    if (!getToken()) { setReady(true); return }
    api('/api/auth/me').then(setUser).catch(() => setToken(null)).finally(() => setReady(true))
  }, [])

  const login = async (email, password) => {
    const r = await api('/api/auth/login', { method: 'POST', body: { email, password } })
    setToken(r.access_token); setUser(r.user)
  }
  const register = async (body) => {
    const r = await api('/api/auth/register', { method: 'POST', body })
    setToken(r.access_token); setUser(r.user)
  }
  const logout = () => { setToken(null); setUser(null) }

  return (
    <Ctx.Provider value={{ user, meta, ready, login, register, logout, notify }}>
      {children}
      {toast && <div className={`toast ${toast.kind === 'error' ? 'error' : ''}`}>{toast.msg}</div>}
    </Ctx.Provider>
  )
}

export const useApp = () => useContext(Ctx)
