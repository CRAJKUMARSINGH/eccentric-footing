// patch 012 (patch 010 §C6) — calculator smoke: the field-validation gate.
// Validity is the one piece of client logic the calculator owns; the pressure
// math itself runs in calculate.js (pure, unchanged since patch 009) — the
// smoke asserts the UI gates on it, not the numbers.
import { fireEvent, render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import FootingResultant from './FootingResultant.jsx'

describe('Footing resultant calculator', () => {
  it('renders a worked result for the default example', () => {
    render(<FootingResultant />)

    expect(screen.getByRole('status')).not.toHaveTextContent('Check inputs')
    expect(screen.getByText('Vertical resultant')).toBeInTheDocument()
    expect(screen.getByText('Gross contact pressure')).toBeInTheDocument()
  })

  it('gates on invalid geometry', () => {
    render(<FootingResultant />)

    fireEvent.change(screen.getByLabelText(/Length along X/i), { target: { value: '' } })

    expect(screen.getByRole('status')).toHaveTextContent('Check inputs')
    expect(screen.getByText(/Enter finite loads/)).toBeInTheDocument()
  })

  it('gates on a zero plan dimension', () => {
    render(<FootingResultant />)

    fireEvent.change(screen.getByLabelText(/Width along Y/i), { target: { value: '0' } })

    expect(screen.getByRole('status')).toHaveTextContent('Check inputs')
  })
})
