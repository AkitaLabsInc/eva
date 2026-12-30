import type { IncomingMessage } from 'node:http'
import { Readable } from 'node:stream'

import type { GatewayDownloadResponse } from './gateway-file-download'

// Range parallelism is useful on a long link, but a single save must not occupy the download pool.
const MIB = 1024 * 1024
const firstRange = `bytes=0-${MIB - 1}`
type Load = (range: string, validator: string) => Promise<IncomingMessage>

class RepresentationChanged extends Error {
  constructor() {
    super('The file changed or the server returned a different range. Download again.')
  }
}

interface Version {
  size: number
  etag: string
}

function describe(response: IncomingMessage): Version | null {
  const match = /^bytes 0-\d+\/(\d+)$/.exec(response.headers['content-range'] ?? '')
  const size = Number(match?.[1])
  const etag = response.headers.etag
  if (!Number.isSafeInteger(size) || size <= 0 || !etag || !/^"[^"]+"$/.test(etag)) {
    return null
  }
  return { size, etag }
}

async function readPart(response: IncomingMessage, version: Version, start: number, end: number): Promise<Buffer> {
  const headers = response.headers
  const length = end - start + 1
  if (response.statusCode !== 206 || headers.etag !== version.etag ||
      headers['content-range'] !== `bytes ${start}-${end}/${version.size}` ||
      (headers['content-encoding'] && headers['content-encoding'] !== 'identity') ||
      (headers['content-length'] && Number(headers['content-length']) !== length)) {
    response.destroy()
    throw new RepresentationChanged()
  }

  const bytes = Buffer.allocUnsafe(length)
  let offset = 0
  for await (const part of response) {
    if (offset + part.length > length) {
      throw new RepresentationChanged()
    }
    bytes.set(part, offset)
    offset += part.length
  }
  if (offset !== length) {
    throw new Error('Incomplete file range')
  }
  return bytes
}

/** A retry replaces just the incomplete part. No partial or unverified bytes reach the save stream. */
function rangeDownload(
  first: IncomingMessage,
  version: Version,
  load: Load,
  signal: AbortSignal
): GatewayDownloadResponse {

  async function part(start: number, end: number, initial?: IncomingMessage) {
    for (let attempt = 0; ; attempt++) {
      signal.throwIfAborted()
      try {
        const response = initial && !attempt ? initial : await load(`bytes=${start}-${end}`, version.etag)
        return await readPart(response, version, start, end)
      } catch (error) {
        if (error instanceof RepresentationChanged || attempt >= 1) {
          throw error
        }
      }
    }
  }

  async function* ordered(file: Version) {
    let offset = Math.min(file.size, MIB)
    yield await part(0, offset - 1, first)
    let length = MIB
    while (offset < file.size) {
      const start = performance.now()
      const group: Promise<Buffer>[] = []
      while (offset < file.size && group.length < 2) {
        const end = Math.min(offset + length, file.size)
        group.push(part(offset, end - 1))
        offset = end
      }
      const parts = await Promise.all(group)
      const ms = performance.now() - start
      if (ms < 400) {
        length = Math.min(length * 2, 4 * MIB)
      }
      if (ms > 2000) {
        length = Math.max(length / 2, MIB / 4)
      }
      yield* parts
    }
  }

  // Readable.from is lazy. No extra range is requested while the user chooses a destination.
  const stream = Readable.from(ordered(version), { objectMode: false })
  const headers = { ...first.headers, 'content-length': String(version.size) }
  delete headers['content-range']
  delete headers['transfer-encoding']
  return Object.assign(stream, { headers, statusCode: 200 })
}

/** Only repeatable file routes. A URL ticket can be spent exactly once. Native grants
 * are minted inside open(), so each range and retry always gets its own grant. */
export async function openFile(
  url: URL,
  open: (range?: string, validator?: string) => Promise<IncomingMessage>,
  signal: AbortSignal
): Promise<GatewayDownloadResponse> {
  const ranged = /\/api\/(?:fs\/download|ops\/backup\/download)$/.test(url.pathname) &&
    !url.searchParams.has('ticket')
  let response = await open(ranged ? firstRange : undefined)
  if (ranged && response.statusCode === 206) {
    const version = describe(response)
    if (version) {
      // The first body can fail during the dialog. Iteration sees that failure on resume.
      response.on('error', () => undefined)
      return rangeDownload(response, version, open, signal)
    }
  }
  if (ranged && (response.statusCode === 206 || response.statusCode === 416)) {
    // A weak validator or empty file needs one ordinary GET before opening a dialog.
    response.destroy()
    response = await open()
  }
  if (response.statusCode === 206) {
    response.destroy()
    throw new Error('Unexpected partial download')
  }
  return response
}
