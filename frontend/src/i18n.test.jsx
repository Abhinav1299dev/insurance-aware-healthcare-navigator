import { describe, expect, it } from 'vitest'
import { fireEvent, render, screen } from '@testing-library/react'
import { LangProvider, LangSelect, useT } from './i18n'

function Probe() {
  const { t } = useT()
  return <><span>{t('Find care')}</span><span>{t('Riverside Multispeciality')}</span></>
}

describe('language switch', () => {
  it('translates known strings and leaves names untouched', () => {
    localStorage.clear()
    render(<LangProvider><LangSelect /><Probe /></LangProvider>)
    expect(screen.getByText('Find care')).toBeInTheDocument()
    fireEvent.change(screen.getByRole('combobox'), { target: { value: 'hi' } })
    expect(screen.getByText('इलाज खोजें')).toBeInTheDocument()
    fireEvent.change(screen.getByRole('combobox'), { target: { value: 'mr' } })
    expect(screen.getByText('उपचार शोधा')).toBeInTheDocument()
    expect(screen.getByText('Riverside Multispeciality')).toBeInTheDocument()
    expect(localStorage.getItem('lang')).toBe('mr')
    expect(document.documentElement.lang).toBe('mr')
  })
})
