import { fireEvent, render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { Cited, Confidence, Verdict } from './ui'

describe('<Cited>', () => {
  it('turns [code] citations into buttons and keeps the text around them', () => {
    const onCite = vi.fn()
    const { container } = render(<Cited text="Room rent is capped [C-4.2] and co-pay applies [EXCL-7]." onCite={onCite} />)
    expect(container.textContent).toBe('Room rent is capped C-4.2 and co-pay applies EXCL-7.')
    const buttons = screen.getAllByRole('button')
    expect(buttons.map((b) => b.textContent)).toEqual(['C-4.2', 'EXCL-7'])
    fireEvent.click(buttons[1])
    expect(onCite).toHaveBeenCalledWith('EXCL-7')
  })

  it('renders plain text without citations', () => {
    render(<Cited text="No citations here" />)
    expect(screen.queryByRole('button')).toBeNull()
    expect(screen.getByText('No citations here')).toBeInTheDocument()
  })
})

describe('<Verdict>', () => {
  it.each([
    ['eligible, cashless', 'Cashless'],
    ['eligible, reimbursement only', 'Reimbursement'],
    ['not eligible', 'Not covered'],
  ])('shows %s as %s', (v, label) => {
    render(<Verdict v={v} />)
    expect(screen.getByText(label)).toBeInTheDocument()
  })
})

describe('<Confidence>', () => {
  it('shows a dash when unknown', () => {
    render(<Confidence value={null} />)
    expect(screen.getByText('—')).toBeInTheDocument()
  })
  it('shows the percentage and a colour band', () => {
    const { container } = render(<Confidence value={0.6} />)
    expect(screen.getByText('60%')).toBeInTheDocument()
    expect(container.querySelector('i')).toHaveClass('conf-mid')
  })
})

describe('splitNumber (count-up figures)', async () => {
  const { splitNumber } = await import('./motion')
  it.each([
    ['₹1,35,000', ['₹', 135000, '']],
    ['87%', ['', 87, '%']],
    ['12.5 min', ['', 12.5, ' min']],
    [3, ['', 3, '']],
    ['—', null],
  ])('splits %s', (v, out) => expect(splitNumber(v)).toEqual(out))
})
