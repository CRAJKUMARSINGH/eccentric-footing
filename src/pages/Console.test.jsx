// patch 012 (patch 010 §C6) — Console smoke: runs, review and artifact receipt
// rendering. Artifacts preview through the C2 /preview URL (an <img>, never a
// client-side DXF parse).
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'

import Console from './Console.jsx'
import { fetchRouter } from '../test/setup.js'

const STATE = {
  status: 'COMPLETED',
  phase: 'EXPORT',
  state_source: 'output/pipeline_run.jsonl',
  deliverables: [
    { kind: 'DXF', name: 'sheet.dxf', path: 'out/peb/07_drawings/sheet.dxf',
      size: 2048, mtime: '2026-12-30 09:00' },
  ],
}

const renderConsole = (routes) => {
  vi.stubGlobal('fetch', vi.fn(fetchRouter(routes)))
  return render(
    <MemoryRouter>
      <Console />
    </MemoryRouter>,
  )
}

describe('ECC Console', () => {
  it('shows the empty run list on the Pipeline tab', async () => {
    renderConsole({ '/api/automation/state': STATE, '/api/runs': [], '/api/review': {} })

    expect(await screen.findByText('No runs recorded yet.')).toBeInTheDocument()
  })

  it('previews a DXF deliverable through the server /preview route', async () => {
    const user = userEvent.setup()
    renderConsole({ '/api/automation/state': STATE, '/api/runs': [], '/api/review': {} })

    await user.click(screen.getByRole('button', { name: 'Artifacts' }))

    const img = await screen.findByAltText('Preview of sheet.dxf')
    expect(img.getAttribute('src')).toBe('/preview/out/peb/07_drawings/sheet.dxf')
  })

  it('renders the review table from /api/review', async () => {
    const user = userEvent.setup()
    renderConsole({
      '/api/automation/state': STATE,
      '/api/runs': [],
      '/api/review': { verdict: 'CONDITIONAL', actions: 2 },
    })

    await user.click(screen.getByRole('button', { name: 'Review' }))

    expect(await screen.findByText('verdict')).toBeInTheDocument()
    expect(screen.getByText('CONDITIONAL')).toBeInTheDocument()
  })
})
