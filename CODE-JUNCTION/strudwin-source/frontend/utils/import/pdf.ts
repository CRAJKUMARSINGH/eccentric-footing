// Best-effort PDF text extraction for Strudwin's design-brief import.
//
// Scans the raw PDF bytes for FlateDecode content streams, inflates them with
// the browser's native DecompressionStream, and pulls text from Tj / TJ text
// operators. Works for simply-generated PDFs (print-to-PDF, CAD text notes);
// falls back with guidance when nothing is recoverable.

export interface PdfExtract {
  text: string
  ok: boolean
  warnings: string[]
}

const decoder = new TextDecoder('latin1')

export async function extractPdfText(file: File | ArrayBuffer): Promise<PdfExtract> {
  const warnings: string[] = []
  const buf = file instanceof ArrayBuffer ? file : await file.arrayBuffer()
  const raw = decoder.decode(buf)

  if (!raw.startsWith('%PDF')) {
    return { text: '', ok: false, warnings: ['Not a PDF file.'] }
  }

  const chunks: string[] = []
  const marker = /stream\r?\n?/g
  let match: RegExpExecArray | null
  while ((match = marker.exec(raw)) !== null) {
    const start = match.index + match[0].length
    const end = raw.indexOf('endstream', start)
    if (end < 0) break
    const slice = raw.slice(start, end)
    const prevObj = raw.lastIndexOf('obj', match.index)
    const header = raw.slice(prevObj, match.index)
    const isFlate = header.includes('FlateDecode')
    marker.lastIndex = end
    if (!isFlate) {
      // Uncompressed content stream — keep as-is.
      if (slice.includes('Tj') || slice.includes('TJ')) chunks.push(slice)
      continue
    }
    try {
      const bytes = new Uint8Array(slice.length)
      for (let i = 0; i < slice.length; i++) bytes[i] = slice.charCodeAt(i) & 0xff
      const ds = new DecompressionStream('deflate')
      const stream = new Blob([bytes]).stream().pipeThrough(ds)
      const inflated = await new Response(stream).text()
      if (included(inflated)) chunks.push(inflated)
    } catch {
      // Not a zlib stream (e.g. image data) — ignore.
    }
  }

  const text = chunks
    .join('\n')
    .replace(/\r/g, '')
    // Pull text-show operators: (string) Tj  and  [ (a) (b) ] TJ
    .replace(/\[((?:\([^)]*\)|[^\]])*)\]\s*TJ/g, (_m, body: string) => {
      const parts = [...body.matchAll(/\((?:\\.|[^\\)])*\)/g)].map((s) => s[0].slice(1, -1).replace(/\\([()\\])/g, '$1'))
      return parts.join('')
    })
    .replace(/\((?:\\.|[^\\)])*\)\s*Tj/g, (m) => m.slice(1, -3).replace(/\\([()\\])/g, '$1'))
    .replace(/T\*|Td|TD|ET|BT/g, '\n')
    .replace(/\n{2,}/g, '\n')
    .trim()

  if (!text) {
    warnings.push('No text could be extracted — the PDF may be scanned images or use encodings this extractor cannot read. Copy the brief into a TXT file instead.')
    return { text: '', ok: false, warnings }
  }
  if (chunks.length === 0) warnings.push('Extracted from uncompressed streams only.')
  return { text, ok: true, warnings }
}

function included(s: string): boolean {
  return s.includes('Tj') || s.includes('TJ')
}
