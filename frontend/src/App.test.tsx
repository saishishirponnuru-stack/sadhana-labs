import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import App from './App'

describe('foundation routes', () => {
  it('explains that the evidence features are not implemented yet', () => {
    render(<App />)

    expect(
      screen.getByRole('heading', { name: /practice that\s*proves itself/i }),
    ).toBeInTheDocument()
    expect(
      screen.getByText(/evidence engine and daily priorities are planned next/i),
    ).toBeInTheDocument()
    expect(
      screen.getByAltText(/hollow claimed-skill nodes and solid evidence nodes/i),
    ).toBeInTheDocument()
  })
})
