// patch 012 (patch 010 §C6) — Automation smoke: polling renders the server's
// verdict, and the lane trigger surfaces the server's lane. No design number is
// computed here; every field comes from the mocked Flask response (§C8).
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import Automation from './Automation.jsx'
import { fetchRouter } from '../test/setup.js'

const STATE = {
  status: 'RUNNING',
  phase: 'DESIGN',
  state_source: 'output/pipeline_run.jsonl',
  stage_index: 1,
  stages: ['MODEL_BUILD', 'DESIGN', 'EXPORT'],
  events: [],
  log_tail: [],
  solver: { state: 'READY', code: 0, code_name: 'OK',
            struds_exe: 'C:/STRUDWIN/strudwin.exe' },
}

describe('Automation dashboard', () => {
  it('renders the pipeline status and the solver verdict from the server', async () => {
    vi.stubGlobal('fetch', vi.fn(fetchRouter({ '/api/automation/state': STATE })))
    render(<Automation />)

    expect(await screen.findByText('READY')).toBeInTheDocument()
    expect(screen.getAllByText('RUNNING').length).toBeGreaterThan(0)
    expect(screen.getAllByText('DESIGN').length).toBeGreaterThan(0)
    expect(screen.getAllByText(/strudwin\.exe/).length).toBeGreaterThan(0)
  })

  it('shows the server state is unreadable without inventing one', async () => {
    vi.stubGlobal('fetch', vi.fn(fetchRouter({
      '/api/automation/state': () => ({ ok: false, status: 500, statusText: 'Server Error',
        headers: { get: () => null }, json: async () => ({}), text: async () => '' }),
    })))
    render(<Automation />)

    expect(await screen.findByText(/Could not read automation state/)).toBeInTheDocument()
  })

  it('reports the lane the server acknowledges on trigger', async () => {
    const user = userEvent.setup()
    vi.stubGlobal('fetch', vi.fn(fetchRouter({
      '/api/automation/state': STATE,
      '/api/pipeline/run': { lane: 'shadow', code: 0 },
    })))
    render(<Automation />)
    await screen.findByText('READY')

    await user.click(screen.getByRole('button', { name: /Run default lane/ }))

    expect(await screen.findByText('shadow')).toBeInTheDocument()
  })
})
