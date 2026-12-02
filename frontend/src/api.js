const BASE = import.meta.env.VITE_API_URL || ''

// The session lives in an httpOnly cookie set by the server, so no token is ever
// stored where page scripts could read it. Every request sends the CSRF header
// the backend requires for cookie-authenticated writes.
const CSRF_HEADER = { 'X-Requested-With': 'navigator' }

// Requests whose 401 means "not signed in", not "session expired".
const NO_REDIRECT = ['/api/auth/login', '/api/auth/me']

export async function api(path, { method = 'GET', body, form, raw } = {}) {
  const headers = { ...CSRF_HEADER }
  let payload
  if (form) payload = form
  else if (body !== undefined) { headers['Content-Type'] = 'application/json'; payload = JSON.stringify(body) }
  const res = await fetch(BASE + path, { method, headers, body: payload, credentials: 'include' })
  if (res.status === 401 && !NO_REDIRECT.includes(path)) {
    const here = location.pathname
    if (!here.startsWith('/login') && !here.startsWith('/register')) location.assign('/login')
  }
  if (raw) return res
  if (res.status === 204) return null
  const data = await res.json().catch(() => ({}))
  if (!res.ok) {
    const d = data.detail
    const msg = Array.isArray(d) ? d.map(x => `${x.loc?.slice(-1)[0]}: ${x.msg}`).join('; ') : d || res.statusText
    throw new Error(msg)
  }
  return data
}

export const inr = (x) => {
  if (x == null || Number.isNaN(x)) return '—'
  return '₹' + Math.round(x).toLocaleString('en-IN')
}
export const pct = (x, d = 0) => (x == null ? '—' : `${(x * 100).toFixed(d)}%`)
export const titleCase = (s) => (s || '').replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase())
export const fmtDate = (s) => (s ? new Date(s).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' }) : '—')
export const fmtTime = (s) => (s ? new Date(s).toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }) : '—')
