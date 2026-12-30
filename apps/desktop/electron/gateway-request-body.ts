import crypto from 'node:crypto'
import { promisify } from 'node:util'
import * as zlib from 'node:zlib'

// Assemble a single-file multipart/form-data body (FastAPI `UploadFile`
// endpoints, e.g. kanban attachments). Hand-rolled because node's http has no
// FormData and the payload is one file — a dependency would be overkill.
export function multipartBody(upload: { filename: string; contentType?: string; bytes: ArrayBuffer }) {
  const boundary = `----hermes-${crypto.randomBytes(12).toString('hex')}`
  const filename = String(upload.filename || 'file').replace(/["\r\n]/g, '_')

  const body = Buffer.concat([
    Buffer.from(
      `--${boundary}\r\n` +
        `Content-Disposition: form-data; name="file"; filename="${filename}"\r\n` +
        `Content-Type: ${upload.contentType || 'application/octet-stream'}\r\n\r\n`
    ),
    Buffer.from(upload.bytes),
    Buffer.from(`\r\n--${boundary}--\r\n`)
  ])

  return { body, contentType: `multipart/form-data; boundary=${boundary}` }
}

interface WireChunk {
  body: Buffer
  contentType: string
  headers: Record<string, string>
}

const SAMPLE = 32 * 1024

// Archives are often already deflated. Avoid compressing multi-MiB chunks on the main thread.
async function smaller(bytes: Buffer): Promise<Buffer | null> {
  if (bytes.length < SAMPLE || !zlib.zstdCompress) {
    return null
  }
  const compress = promisify(zlib.zstdCompress)
  const sample = await compress(bytes.subarray(0, SAMPLE))
  if (sample.length >= 0.9 * SAMPLE) {
    return null
  }
  const compressed = bytes.length === SAMPLE ? sample : await compress(bytes)
  return compressed.length < bytes.length * 0.9 ? compressed : null
}

export function bulkTransfer(path: string): boolean {
  return path.endsWith('/api/ops/backup/chunk') || path.endsWith('/api/ops/transfer/chunk')
}

/** The first JSON write negotiates support. Older peers and other request types keep their wire format. */
export async function transferChunk(path: string, method: string, value: unknown): Promise<WireChunk | null> {
  if (method !== 'POST' || !path.endsWith('/api/ops/transfer/chunk') || !value || typeof value !== 'object') {
    return null
  }
  const { binary, data, offset, sha256, upload_id, zstd } = value as Record<string, unknown>
  if (
    binary !== true || typeof data !== 'string' || typeof offset !== 'number' || !Number.isSafeInteger(offset) ||
    offset <= 0 || typeof upload_id !== 'string' || !/^[a-f0-9]{24}$/.test(upload_id) ||
    typeof sha256 !== 'string' || !/^[a-f0-9]{64}$/.test(sha256)
  ) {
    return null
  }

  const bytes = Buffer.from(data, 'base64')
  const compressed = zstd === true ? await smaller(bytes) : null
  return {
    body: compressed ?? bytes,
    contentType: 'application/octet-stream',
    headers: {
      'X-Eva-Offset': String(offset),
      'X-Eva-Sha256': sha256,
      'X-Eva-Upload-Id': upload_id,
      ...(compressed && { 'X-Eva-Compression': 'zstd' })
    }
  }
}
