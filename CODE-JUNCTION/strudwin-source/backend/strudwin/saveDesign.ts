type Params = {
  id?: number
  name: string
  module: string
  code: string
  notes?: string
  inputs: Record<string, unknown>
}

export default async function (req: { params: Params; user: User }) {
  const { id, name, module, code, notes, inputs } = req.params
  if (!name || !module || !inputs) {
    throw new Error('name, module and inputs are required')
  }
  if (id) {
    await retoolDb.query(
      `UPDATE strudwin_designs SET name = $1, module = $2, code = $3, notes = $4, inputs = $5::jsonb, updated_at = now() WHERE id = $6`,
      [name, module, code, notes ?? null, JSON.stringify(inputs), id],
    )
    return { id, updated: true }
  }
  const result = await retoolDb.query<{ id: number }>(
    `INSERT INTO strudwin_designs (name, module, code, notes, inputs, created_by) VALUES ($1, $2, $3, $4, $5::jsonb, $6) RETURNING id`,
    [name, module, code, notes ?? null, JSON.stringify(inputs), req.user.email ?? req.user.id ?? null],
  )
  return { id: result.data[0]?.id, created: true }
}
