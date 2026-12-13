type Params = {
  id: number
}

export default async function (req: { params: Params; user: User }) {
  const rows = await retoolDb.query('SELECT * FROM strudwin_designs WHERE id = $1', [req.params.id])
  return rows.data[0] ?? null
}
