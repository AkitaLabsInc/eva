import { describe, expect, it, vi } from 'vitest'

import type { HermesApiRequest } from '@/global'

import {
  base64Bytes,
  CHUNK_BYTES,
  copyArchive,
  failureText,
  runBackup,
  transferAgent,
  type TransferEndpoint,
  type TransferProgress,
  type TransferRequestFn
} from './agent-transfer'
import { b64, fakeBackends, instant, SOURCE, TARGET } from './agent-transfer.test-util'
import * as network from './voice-network'

vi.mock('@/lib/hermes-cloud-agents', () => ({ connectCloudAgent: async () => 'saved', transferRequest: vi.fn() }))
vi.mock('@/api/client', async importOriginal => ({
  ...(await importOriginal<Record<string, unknown>>()),
  ambientOwnerConnectionId: vi.fn(() => undefined)
}))

describe('transferAgent', () => {
  it('streams the archive chunk by chunk from the source to the cloud agent, then restores it', async () => {
    const archive = Uint8Array.from({ length: 300 }, (_, i) => i % 251)

    const { calls, request, uploads } = fakeBackends(archive, {
      chunk: 90,
      flaky: 3,
      messagingOff: ['Telegram', 'Discord'],
      routinesPaused: 2
    })

    const progress: TransferProgress[] = []

    const result = await transferAgent(request, SOURCE, TARGET, p => progress.push(p), { timing: instant })

    expect(result).toEqual({
      gatewayDown: false,
      messagingOff: ['Telegram', 'Discord'],
      routinesPaused: 2,
      undoArchive: '/cloud/pre-transfer.zip'
    })
    expect(progress[0].phase).toBe('backup')
    expect(progress.at(-1)?.phase).toBe('restore')
    expect(progress.filter(p => p.phase === 'upload').map(p => p.fraction)).toEqual([0, 0.3, 0.6, 0.9, 1])

    const reads = calls.filter(c => c.req.path.startsWith('/api/ops/backup/chunk'))
    expect(reads.every(c => c.owner === SOURCE)).toBe(true)
    expect(reads[0].req.path).toContain(`archive=${encodeURIComponent('/home/u/.hermes/backups/b.zip')}`)
    expect(reads[0].req.path).toContain(`length=${CHUNK_BYTES}`)

    // Each source chunk goes to the target as the same base64 string, interleaved read → write.
    const writes = calls.filter(c => c.req.path === '/api/ops/transfer/chunk')
    expect(writes).toHaveLength(4)
    expect(writes.every(c => c.owner === TARGET && c.req.method === 'POST' && !c.req.upload)).toBe(true)
    const order = calls.map(c => c.req.path.split('?')[0]).filter(p => p.includes('chunk'))
    expect(order).toEqual(Array(4).fill(['/api/ops/backup/chunk', '/api/ops/transfer/chunk']).flat())
    expect(writes.map(c => (c.req.body as { offset: number }).offset)).toEqual([0, 90, 180, 270])
    expect(uploads.get('up-1')).toEqual(archive)

    const restore = calls.find(c => c.req.path === '/api/ops/transfer/restore')!
    expect(restore).toMatchObject({ owner: TARGET, req: { body: { size: 300, upload_id: 'up-1' }, method: 'POST' } })
    expect(calls.some(c => c.owner === TARGET && c.req.path === '/api/actions/import/status?lines=40')).toBe(true)
  })

  it('retries a transient read and re-syncs after the target reports an offset gap', async () => {
    const archive = Uint8Array.from({ length: 250 }, (_, i) => i % 7)
    const { request, uploads } = fakeBackends(archive, { chunk: 100, gapAt: 50, sourceFlaky: 1 })

    await transferAgent(request, SOURCE, TARGET, () => undefined, { timing: instant })

    expect(uploads.get('up-1')).toEqual(archive)
  })

  it('refuses a truncated archive instead of restoring it', async () => {
    const { calls, request } = fakeBackends(new Uint8Array([1, 2, 3]))

    const truncated: TransferRequestFn = async <T>(owner: TransferEndpoint, req: HermesApiRequest) =>
      req.path.startsWith('/api/ops/backup/chunk')
        ? ({ data: b64(new Uint8Array([1])), done: true, offset: 0, size: 2 } as T)
        : request<T>(owner, req)

    await expect(transferAgent(truncated, SOURCE, TARGET, () => undefined, { timing: instant })).rejects.toThrow(
      'The backup changed while it was being read. Try again.'
    )
    expect(calls.some(c => c.req.path === '/api/ops/transfer/restore')).toBe(false)
  })

  it('stops copying when canceled and never asks the cloud agent to restore', async () => {
    const controller = new AbortController()

    const backend = fakeBackends(
      Uint8Array.from({ length: 300 }, (_, i) => i),
      { chunk: 100 }
    )

    const request: TransferRequestFn = async <T>(owner: TransferEndpoint, req: HermesApiRequest) => {
      const response = await backend.request<T>(owner, req)

      if (req.path === '/api/ops/transfer/chunk') {
        controller.abort(new Error('user canceled'))
      }

      return response
    }

    await expect(
      transferAgent(request, SOURCE, TARGET, () => undefined, { signal: controller.signal, timing: instant })
    ).rejects.toThrow('user canceled')
    expect(backend.calls.filter(c => c.req.path === '/api/ops/transfer/chunk')).toHaveLength(1)
    expect(backend.calls.some(c => c.req.path === '/api/ops/transfer/restore')).toBe(false)
  })
})

describe('runBackup', () => {
  it('rejects a backup response without a path before polling', async () => {
    const calls: string[] = []

    const request: TransferRequestFn = async <T>(_owner: TransferEndpoint, req: HermesApiRequest) => {
      calls.push(req.path)

      return { name: 'backup' } as T
    }

    await expect(runBackup(request, SOURCE, undefined, { timing: instant })).rejects.toThrow(
      'The backup did not say where it was written.'
    )
    expect(calls).toEqual(['/api/ops/backup'])
  })
})

describe('base64Bytes', () => {
  it('counts decoded bytes from padding alone', () => {
    for (const length of [0, 1, 2, 3, 4, 5]) {
      expect(base64Bytes(b64(new Uint8Array(length)))).toBe(length)
    }
  })
})

describe('failureText', () => {
  it("names the files the import could not restore, not the log's last lines", () => {
    const lines = [
      'Import incomplete: 355 files restored in 3.2s',
      '  Target: ~/.',
      '',
      '  Warnings (1 files skipped):',
      '  memories/MEMORY.md: [Errno 13] Permission denied',
      'Running in Docker: start the gateway with eva gateway run',
      'Import incomplete: 1 file(s) were not restored (see Warnings above). Fix the cause and re-run the import.'
    ]

    expect(failureText(lines)).toBe('Warnings (1 files skipped):\nmemories/MEMORY.md: [Errno 13] Permission denied')
    expect(failureText(['a', 'b', 'c', 'Error: bad archive'])).toBe('b\nc\nError: bad archive')
  })

  it('promises nothing when other files failed too', () => {
    const lines = [
      '  Warnings (2 files skipped):',
      '  memories/MEMORY.md: [Errno 13] Permission denied',
      "  _external/.honcho/config.json: left out because no memory provider installed when this import started declares this path",
      '',
      "Import incomplete: 2 file(s) were not restored (see Warnings above). This import installed memory provider plugin 'honcho'; running the same import again may restore 1 of them.",
      '  eva -p default import --force --keep-host -- /cloud/backups/transfer-upload.zip',
      'Fix the cause for the other 1, then run the same import again; it may restore the 1 left out for now.'
    ]

    expect(failureText(lines).split('\n')).toEqual([
      'Warnings (2 files skipped):',
      'memories/MEMORY.md: [Errno 13] Permission denied',
      "_external/.honcho/config.json: left out because no memory provider installed when this import started declares this path"
    ])
  })
})


it('overlaps one verified read with the pending write and refuses a replaced source', async () => {
  const archive = new Uint8Array(20)
  const fake = fakeBackends(archive, { chunk: 10 })
  let reads = 0
  let readAhead = false
  const request: TransferRequestFn = async <T>(owner: TransferEndpoint, req: HermesApiRequest) => {
    const response = await fake.request<T>(owner, req)
    if (req.path.startsWith('/api/ops/backup/chunk')) {
      reads++
      return { ...response, revision: String(reads), sha256: 'f'.repeat(64) }
    }
    if (req.path === '/api/ops/transfer/chunk') {
      readAhead = reads === 2
    }
    return response
  }
  await expect(transferAgent(request, SOURCE, TARGET, () => undefined, { timing: instant })).rejects.toThrow(/changed/)
  expect(readAhead).toBe(true)
  expect(fake.calls.filter(c => c.req.path === '/api/ops/transfer/chunk')).toHaveLength(1)
  expect(fake.calls.some(c => c.req.path.endsWith('/restore'))).toBe(false)
})

it('keeps a single small request in flight during a call and switches format only after acknowledgement', async () => {
  const voice = vi.spyOn(network, 'voiceTrafficActive').mockReturnValue(true)
  const events: string[] = []
  const request: TransferRequestFn = async <T>(_owner: TransferEndpoint, req: HermesApiRequest) => {
    if (req.path.startsWith('/api/ops/backup/chunk')) {
      const query = new URL(req.path, 'https://example.invalid').searchParams
      const offset = Number(query.get('offset'))
      events.push(`read ${query.get('length')}`)
      return {
        offset, size: 2, done: offset === 1, data: 'YQ==', revision: 'same', sha256: 'f'.repeat(64)
      } as T
    }
    const { offset, binary, zstd } = req.body as { offset: number; binary: boolean; zstd: boolean }
    events.push(binary && zstd ? 'negotiated' : 'json')
    return { upload_id: 'a'.repeat(24), received: offset + 1, binary: true, zstd: true } as T
  }
  try {
    await copyArchive(request, SOURCE, TARGET, 'archive', () => {}, { timing: instant })
    expect(events).toEqual(['read 131072', 'json', 'read 131072', 'negotiated'])
  } finally {
    voice.mockRestore()
  }
})
