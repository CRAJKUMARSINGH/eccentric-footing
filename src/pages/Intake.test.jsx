// patch 012 (patch 010 §C6) — Intake wizard smoke: the repeat-floor helper and
// its guard, and the multipart handoff preview. The arithmetic exercised here
// is form assembly (elevation + spacing), never a design formula (§C8).
import { fireEvent, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import Intake from './NewProject.jsx'
import { fetchRouter } from '../test/setup.js'

describe('Intake wizard', () => {
  it('refuses to add repeat floors with nothing to repeat', async () => {
    const user = userEvent.setup()
    render(<Intake />)

    await user.click(screen.getByRole('button', { name: /Add repeat floors/ }))

    expect(screen.getByText(/Repeat floors needs at least one floor line/)).toBeInTheDocument()
  })

  it('appends spaced REPEAT floors above the last slab elevation', async () => {
    const user = userEvent.setup()
    render(<Intake />)

    fireEvent.change(screen.getByLabelText(/Floor name, slab elevation/), {
      target: { value: 'F1, 3.000, WORKSHEET1' },
    })
    fireEvent.change(screen.getByPlaceholderText('Upper floors'), { target: { value: '2' } })
    fireEvent.change(screen.getByPlaceholderText('Spacing (m)'), { target: { value: '3.2' } })

    await user.click(screen.getByRole('button', { name: /Add repeat floors/ }))

    const floors = screen.getByLabelText(/Floor name, slab elevation/)
    expect(floors.value).toMatch(/F1, 3\.000, WORKSHEET1/)
    expect(floors.value).toMatch(/6\.200, REPEAT/)
    expect(floors.value).toMatch(/9\.400, REPEAT/)
  })

  it('posts the workbook and renders the returned handoff', async () => {
    vi.stubGlobal('fetch', vi.fn(fetchRouter({
      '/new-project': { soil: { net_sbc_kpa: 250 }, floors: ['F1', 'F2'],
                        warnings: ['check setback'] },
    })))
    const user = userEvent.setup()
    render(<Intake />)

    fireEvent.change(screen.getByLabelText(/Project name/), { target: { value: 'Villa' } })
    fireEvent.change(screen.getByLabelText(/Net allowable bearing/), { target: { value: '250' } })
    const file = new File(['xlsx'], 'floors.xlsx',
      { type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' })
    await user.upload(screen.getByLabelText(/Floor workbook/), file)

    // Submit the form directly: jsdom's button-click path can run HTML5
    // constraint validation and swallow the submit event.
    fireEvent.submit(screen.getByRole('button', { name: /Preview project/ }).closest('form'))

    expect(await screen.findByText('Handoff preview')).toBeInTheDocument()
    expect(screen.getByText('net_sbc_kpa')).toBeInTheDocument()
    expect(screen.getAllByText(/check setback/).length).toBeGreaterThan(0)
  })
})
