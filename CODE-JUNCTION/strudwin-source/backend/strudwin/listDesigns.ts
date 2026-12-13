type Params = {
  module?: string
}

export default async function (req: { params: Params; user: User }) {
  const rows = req.params.module
    ? await retoolDb.query(
        'SELECT id, name, module, code, notes, created_by, created_at, updated_at FROM strudwin_designs WHERE module = $1 ORDER BY updated_at DESC LIMIT 100',
        [req.params.module],
      )
    : await retoolDb.query(
        'SELECT id, name, module, code, notes, created_by, created_at, updated_at FROM strudwin_designs ORDER BY updated_at DESC LIMIT 100',
      )
  return rows.data
}
