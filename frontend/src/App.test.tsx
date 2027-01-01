import { fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import App from './App'

describe('foundation routes', () => {
  afterEach(() => {
    window.history.replaceState({}, '', '/')
  })

  it('introduces evidence-based practice and keeps the static equivalent interactive', async () => {
    window.history.replaceState({}, '', '/?static')
    render(<App />)

    expect(
      await screen.findByRole('heading', { name: /practice that\s*proves itself/i }),
    ).toBeInTheDocument()
    expect(
      screen.getByRole('link', { name: 'Sign in' }),
    ).toBeInTheDocument()
    expect(
      screen.getByAltText(/hollow cream claimed-skill nodes and solid green evidence nodes/i),
    ).toBeInTheDocument()
    expect(screen.getByText(/not a placement guarantee/i)).toBeInTheDocument()
    expect(screen.queryByRole('img', { name: /interactive practice loop/i })).not.toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: /claimed · self-reported/i }))
    expect(screen.getByRole('status')).toHaveTextContent(/self-reported skill claim/i)
  })
})
