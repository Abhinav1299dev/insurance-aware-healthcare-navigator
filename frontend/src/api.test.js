import { afterEach, describe, expect, it, vi } from 'vitest'
import { api, fmtDate, inr, pct, titleCase } from './api'

const jsonResponse = (status, data) => ({
  ok: status >= 200 && status < 300,
  status,
  statusText: 'status ' + status,
  json: async () => data,
})

describe('formatters', () => {
  it('formats rupees with Indian digit grouping', () => {
    expect(inr(123456.4)).toBe('₹1,23,456')
    expect(inr(0)).toBe('₹0')
  })
  it('shows a dash for missing numbers', () => {
    expect(inr(null)).toBe('—')
    expect(inr(Number.NaN)).toBe('—')
    expect(pct(null)).toBe('—')
    expect(fmtDate(null)).toBe('—')
  })
  it('formats percentages and titles', () => {
    expect(pct(0.125, 1)).toBe('12.5%')
    expect(pct(0.2)).toBe('20%')
    expect(titleCase('room_rent_limit')).toBe('Room Rent Limit')
  })
})

describe('api()', () => {
  it('sends JSON bodies and returns parsed data', async () => {
    const fetch = vi.fn().mockResolvedValue(jsonResponse(200, { id: 7 }))
    vi.stubGlobal('fetch', fetch)
    await expect(api('/api/things', { method: 'POST', body: { a: 1 } })).resolves.toEqual({ id: 7 })
    const [url, opts] = fetch.mock.calls[0]
    expect(url).toBe('/api/things')
    expect(opts.method).toBe('POST')
    expect(opts.headers['Content-Type']).toBe('application/json')
    expect(opts.body).toBe('{"a":1}')
  })

  it('sends the session cookie and CSRF header, never a stored token', async () => {
    const fetch = vi.fn().mockResolvedValue(jsonResponse(200, {}))
    vi.stubGlobal('fetch', fetch)
    await api('/api/policies')
    const [, opts] = fetch.mock.calls[0]
    expect(opts.credentials).toBe('include')
    expect(opts.headers['X-Requested-With']).toBe('navigator')
    expect(opts.headers.Authorization).toBeUndefined()
  })

  it('returns null for 204 No Content', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse(204)))
    await expect(api('/api/things/1', { method: 'DELETE' })).resolves.toBeNull()
  })

  it('turns FastAPI validation errors into a readable message', async () => {
    const detail = [{ loc: ['body', 'age'], msg: 'Input should be less than 121' }]
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse(422, { detail })))
    await expect(api('/api/auth/register', { method: 'POST', body: {} })).rejects.toThrow(
      'age: Input should be less than 121',
    )
  })

  it('uses the server message for other errors', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse(409, { detail: 'Already exists' })))
    await expect(api('/api/auth/register', { method: 'POST', body: {} })).rejects.toThrow('Already exists')
  })

  describe('on 401', () => {
    const stubLocation = (pathname) => {
      const loc = { pathname, assign: vi.fn() }
      vi.stubGlobal('location', loc)
      return loc
    }
    afterEach(() => vi.unstubAllGlobals())

    it('sends an expired session to the sign-in page', async () => {
      const loc = stubLocation('/policies')
      vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse(401, { detail: 'Invalid or expired token' })))
      await expect(api('/api/policies')).rejects.toThrow('Invalid or expired token')
      expect(loc.assign).toHaveBeenCalledWith('/login')
    })

    it('does not redirect when checking whether anyone is signed in', async () => {
      const loc = stubLocation('/register')
      vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse(401, { detail: 'Not authenticated' })))
      await expect(api('/api/auth/me')).rejects.toThrow()
      expect(loc.assign).not.toHaveBeenCalled()
    })
  })
})
