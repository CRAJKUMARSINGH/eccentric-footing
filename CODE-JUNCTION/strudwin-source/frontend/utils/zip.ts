// Minimal ZIP writer (STORE method, no compression) — produces a valid .zip
// Blob entirely client-side, no dependencies and no network access.

const CRC_TABLE = (() => {
  const table = new Uint32Array(256)
  for (let n = 0; n < 256; n++) {
    let c = n
    for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1
    table[n] = c >>> 0
  }
  return table
})()

function crc32(bytes: Uint8Array): number {
  let crc = 0xffffffff
  for (let i = 0; i < bytes.length; i++) {
    crc = (crc >>> 8) ^ (CRC_TABLE[(crc ^ (bytes[i] as number)) & 0xff] as number)
  }
  return (crc ^ 0xffffffff) >>> 0
}

interface ZipEntry {
  nameBytes: Uint8Array
  data: Uint8Array
  crc: number
  offset: number
}

function dosDateTime(d: Date): { time: number; date: number } {
  const time = (d.getHours() << 11) | (d.getMinutes() << 5) | (d.getSeconds() >> 1)
  const date = ((d.getFullYear() - 1980) << 9) | ((d.getMonth() + 1) << 5) | d.getDate()
  return { time, date }
}

export function makeZip(files: Array<{ name: string; content: string }>): Blob {
  const enc = new TextEncoder()
  const chunks: Uint8Array[] = []
  const central: Uint8Array[] = []
  const entries: ZipEntry[] = []
  let offset = 0
  const { time, date } = dosDateTime(new Date())

  const u16 = (v: number): Uint8Array => new Uint8Array([v & 0xff, (v >> 8) & 0xff])
  const u32 = (v: number): Uint8Array =>
    new Uint8Array([v & 0xff, (v >> 8) & 0xff, (v >> 16) & 0xff, (v >>> 24) & 0xff])

  for (const f of files) {
    const nameBytes = enc.encode(f.name)
    const data = enc.encode(f.content)
    const crc = crc32(data)
    const entry: ZipEntry = { nameBytes, data, crc, offset }
    entries.push(entry)

    const local = new Uint8Array(30 + nameBytes.length)
    local.set(u32(0x04034b50), 0) // local file header signature
    local.set(u16(20), 4) // version needed
    local.set(u16(0x0800), 6) // flags: UTF-8 names
    local.set(u16(0), 8) // method: STORE
    local.set(u16(time), 10)
    local.set(u16(date), 12)
    local.set(u32(crc), 14)
    local.set(u32(data.length), 18)
    local.set(u32(data.length), 22)
    local.set(u16(nameBytes.length), 26)
    local.set(u16(0), 28)
    local.set(nameBytes, 30)
    chunks.push(local, data)

    const cd = new Uint8Array(46 + nameBytes.length)
    cd.set(u32(0x02014b50), 0)
    cd.set(u16(20), 4) // version made by
    cd.set(u16(20), 6) // version needed
    cd.set(u16(0x0800), 8)
    cd.set(u16(0), 10)
    cd.set(u16(time), 12)
    cd.set(u16(date), 14)
    cd.set(u32(crc), 16)
    cd.set(u32(data.length), 20)
    cd.set(u32(data.length), 24)
    cd.set(u16(nameBytes.length), 28)
    cd.set(u32(0), 30) // extra len
    cd.set(u32(0), 32) // comment len
    cd.set(u16(0), 34) // disk
    cd.set(u16(0), 36) // internal attrs
    cd.set(u32(0), 38) // external attrs
    cd.set(u32(entry.offset), 42)
    cd.set(nameBytes, 46)
    central.push(cd)

    offset += local.length + data.length
  }

  const centralSize = central.reduce((s, c) => s + c.length, 0)
  const eocd = new Uint8Array(22)
  eocd.set(u32(0x06054b50), 0)
  eocd.set(u16(0), 4)
  eocd.set(u16(0), 6)
  eocd.set(u16(entries.length), 8)
  eocd.set(u16(entries.length), 10)
  eocd.set(u32(centralSize), 12)
  eocd.set(u32(offset), 16)
  eocd.set(u16(0), 20)

  const all = [...chunks, ...central, eocd]
  const total = all.reduce((s, c) => s + c.length, 0)
  const out = new Uint8Array(total)
  let pos = 0
  for (const c of all) {
    out.set(c, pos)
    pos += c.length
  }
  return new Blob([out], { type: 'application/zip' })
}

export function downloadBlob(filename: string, blob: Blob): void {
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  document.body.appendChild(a)
  a.click()
  a.remove()
  URL.revokeObjectURL(url)
}
