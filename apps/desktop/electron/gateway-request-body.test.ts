import { createHash, randomBytes } from 'node:crypto'
import * as zlib from 'node:zlib'

import { expect, test } from 'vitest'

import { transferChunk } from './gateway-request-body'

const path = '/prefix/api/ops/transfer/chunk'
const upload_id = '1234abcd'.repeat(3)

function chunk(bytes: Buffer) {
  return {
    binary: true, data: bytes.toString('base64'), offset: 512, upload_id,
    sha256: createHash('sha256').update(bytes).digest('hex')
  }
}

test('only an acknowledged backup continuation can switch from JSON to bytes', async () => {
  const bytes = randomBytes(128 * 1024)
  const body = chunk(bytes)
  expect(await transferChunk(path, 'POST', { ...body, upload_id: null })).toBeNull()
  expect(await transferChunk(path, 'POST', { ...body, binary: false })).toBeNull()
  expect(await transferChunk('/api/another', 'POST', body)).toBeNull()
  const raw = await transferChunk(path, 'POST', { ...body, zstd: true })
  expect(raw?.headers).toEqual({
    'X-Eva-Upload-Id': upload_id, 'X-Eva-Offset': '512', 'X-Eva-Sha256': body.sha256
  })
  expect(raw?.body.equals(bytes)).toBe(true)
})

test.skipIf(!zlib.zstdDecompressSync)('compresses useful data only with receiver support', async () => {
  const bytes = Buffer.from('eva\n'.repeat(65536))
  const body = chunk(bytes)
  expect((await transferChunk(path, 'POST', body))?.body.length).toBe(bytes.length)
  const wire = await transferChunk(path, 'POST', { ...body, zstd: true })
  expect(wire?.headers['X-Eva-Compression']).toBe('zstd')
  expect(zlib.zstdDecompressSync(wire!.body).equals(bytes)).toBe(true)
})
