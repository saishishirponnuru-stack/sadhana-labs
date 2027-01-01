import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import App from './App'

describe('foundation routes', () => {
  it('introduces evidence-based practice without implying results', () => {
    render(<App />)

    expect(
      screen.getByRole('heading', { name: /practice that\s*proves itself/i }),
    ).toBeInTheDocument()
    expect(
      screen.getByRole('link', { name: /sign in or try local demo/i }),
    ).toBeInTheDocument()
    expect(
      screen.getByAltText(/hollow claimed-skill nodes and solid evidence nodes/i),
    ).toBeInTheDocument()
    expect(screen.getByText(/no placement outcomes/i)).toBeInTheDocument()
  })
})
