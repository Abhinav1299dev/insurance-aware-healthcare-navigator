import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import Login from './Login'

const app = { user: null, meta: null, login: vi.fn(), register: vi.fn() }
vi.mock('../context', () => ({ useApp: () => app }))

function renderLogin(props = {}) {
  return render(
    <MemoryRouter initialEntries={['/login']}>
      <Routes>
        <Route path="/login" element={<Login {...props} />} />
        <Route path="/" element={<div>Home page</div>} />
      </Routes>
    </MemoryRouter>,
  )
}

describe('<Login>', () => {
  beforeEach(() => {
    app.user = null
    app.meta = { demo_accounts: true }
    app.login = vi.fn()
    app.register = vi.fn()
  })

  it('signs in with the entered details and goes home', async () => {
    app.login.mockResolvedValue()
    renderLogin()
    fireEvent.change(screen.getByLabelText('Email'), { target: { value: 'a@b.co' } })
    fireEvent.change(screen.getByLabelText('Password'), { target: { value: 'secret' } })
    fireEvent.click(screen.getByRole('button', { name: 'Sign in' }))
    await waitFor(() => expect(screen.getByText('Home page')).toBeInTheDocument())
    expect(app.login).toHaveBeenCalledWith('a@b.co', 'secret')
  })

  it('shows the server error and stays on the form', async () => {
    app.login.mockRejectedValue(new Error('Incorrect email or password'))
    renderLogin()
    fireEvent.change(screen.getByLabelText('Email'), { target: { value: 'a@b.co' } })
    fireEvent.change(screen.getByLabelText('Password'), { target: { value: 'wrong' } })
    fireEvent.click(screen.getByRole('button', { name: 'Sign in' }))
    expect(await screen.findByText('Incorrect email or password')).toBeInTheDocument()
    expect(screen.queryByText('Home page')).toBeNull()
  })

  it('signs in as a demo role in one click', async () => {
    app.login.mockResolvedValue()
    renderLogin()
    fireEvent.click(screen.getByRole('button', { name: 'Sign in as Claims officer' }))
    await waitFor(() => expect(screen.getByText('Home page')).toBeInTheDocument())
    expect(app.login).toHaveBeenCalledWith('claims@navigator.local', 'Insurer@12345')
  })

  it('hides demo accounts when the server says they are disabled', () => {
    app.meta = { demo_accounts: false }
    renderLogin()
    expect(screen.queryByRole('button', { name: 'Sign in as Patient' })).toBeNull()
  })

  it('registers with age as a number', async () => {
    app.register.mockResolvedValue()
    renderLogin({ register: true })
    fireEvent.change(screen.getByLabelText('Full name'), { target: { value: 'Asha' } })
    fireEvent.change(screen.getByLabelText('Email'), { target: { value: 'asha@example.com' } })
    fireEvent.change(screen.getByLabelText(/^Password/), { target: { value: 'longenough' } })
    fireEvent.change(screen.getByLabelText('Age'), { target: { value: '41' } })
    fireEvent.click(screen.getByRole('button', { name: 'Create account' }))
    await waitFor(() => expect(app.register).toHaveBeenCalled())
    expect(app.register.mock.calls[0][0]).toMatchObject({ name: 'Asha', email: 'asha@example.com', age: 41 })
  })

  it('redirects home when already signed in', () => {
    app.user = { name: 'X', role: 'patient' }
    renderLogin()
    expect(screen.getByText('Home page')).toBeInTheDocument()
  })
})
