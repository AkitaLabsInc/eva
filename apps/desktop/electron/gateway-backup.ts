import crypto from 'node:crypto'
import type http from 'node:http'

export interface BackupRead {
  length: number
  offset: number
}

// Match the gateway's per-request cap. Only a verified archive slice can use this format.
const MAX_CHUNK = 8 * 1024 * 1024

export function backupRead(url: string): BackupRead | null {
  if (!url.includes('/api/ops/backup/chunk')) {
    return null
  }
  const { pathname, searchParams } = new URL(url)
  if (!pathname.endsWith('/api/ops/backup/chunk') || searchParams.get('verify') !== '1') {
    return null
  }
  const offset = Number(searchParams.get('offset') ?? 0)
  const length = Number(searchParams.get('length') ?? MAX_CHUNK)
  if (!Number.isSafeInteger(offset) || offset < 0 || !Number.isSafeInteger(length) || length <= 0 || length > MAX_CHUNK) {
    return null
  }
  return { length, offset }
}

/** Bound the incoming body before concatenating it. Keep the existing JSON shape at the IPC boundary. */
export function wireBackupRead(
  res: http.IncomingMessage,
  { offset, length }: BackupRead,
  fail: (error: Error) => void,
  settle: (value: Record<string, boolean | number | string>) => void
): void {
  const revision = res.headers['x-eva-revision']
  const size = Number(res.headers['x-eva-size'])
  const expected = Math.min(length, size - offset)
  res.on('error', fail)
  if (
    res.headers['x-eva-offset'] !== String(offset) || !Number.isSafeInteger(size) || expected <= 0 ||
    typeof revision !== 'string' || !/^[a-f0-9]{64}$/.test(revision)
  ) {
    res.destroy(new Error('Invalid backup chunk metadata'))
    return
  }

  const chunks: Buffer[] = []
  const hash = crypto.createHash('sha256')
  let received = 0
  res.on('data', (chunk: Buffer) => {
    received += chunk.length
    if (received > expected) {
      res.destroy(new Error('Oversized backup chunk'))
      return
    }
    hash.update(chunk)
    chunks.push(chunk)
  })
  res.on('end', () => {
    const sha256 = hash.digest('hex')
    if (received !== expected || sha256 !== res.headers['x-eva-sha256']) {
      fail(new Error('Incomplete or corrupt backup chunk'))
      return
    }
    settle({
      data: Buffer.concat(chunks, received).toString('base64'),
      done: offset + received === size,
      offset, revision, sha256, size
    })
  })
}
