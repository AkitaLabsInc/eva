import http from 'node:http'
import https from 'node:https'

import { downloadAgentFor, withRetry } from './api-transport'
import { openFile } from './gateway-range-download'
import { destroyStalledBody } from './gateway-file-download'
import { DEFAULT_FETCH_TIMEOUT_MS, resolveTimeoutMs } from './hardening'
import { nativeGatewayHttpHeaders } from './local-gateway'

// Retry a connection or a validated range, never the save dialog or destination write.
export async function downloadViaTokenToFile(url, token, ctx, finalizeGatewayDownload, options: any = {}) {
  const parsed = new URL(url)

  if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') {
    throw new Error(`Unsupported Eva backend URL protocol: ${parsed.protocol}`)
  }

  const controller = new AbortController()
  const connect = async (range?: string, validator?: string) => {
    const headers = options.gatewayDescriptor
      ? await nativeGatewayHttpHeaders(options.gatewayDescriptor, url)
      : options.bearer ? { Authorization: `Bearer ${options.bearer}` } : { 'X-Hermes-Session-Token': token }

    return new Promise<http.IncomingMessage>((resolve, reject) => {
      const client = parsed.protocol === 'https:' ? https : http
      const timeoutMs = resolveTimeoutMs(options.timeoutMs, DEFAULT_FETCH_TIMEOUT_MS)

      const req = client.request(parsed, {
        agent: downloadAgentFor(parsed.protocol),
        method: 'GET',
        signal: controller.signal,
        headers: {
          ...headers,
          ...(range && { Range: range, 'Accept-Encoding': 'identity' }),
          ...(validator && { 'If-Range': validator })
        }
      }, response => {
        req.setTimeout(0)
        if (response.statusCode && response.statusCode >= 300 && response.statusCode < 400) {
          response.destroy()
          reject(new Error(`Unexpected download redirect (${response.statusCode})`))
          return
        }
        destroyStalledBody(response, resolveTimeoutMs(options.bodyIdleTimeoutMs, DEFAULT_FETCH_TIMEOUT_MS))
        resolve(response)
      })

      req.on('error', reject)
      req.setTimeout(timeoutMs, () => req.destroy(new Error(`Timed out connecting to Eva backend after ${timeoutMs}ms`)))
      req.end()
    })
  }

  const open = (range?: string, validator?: string) => validator
    ? connect(range, validator)
    : withRetry(() => connect(range), { method: 'GET' })
  try {
    const res = await openFile(parsed, open, controller.signal)
    return await finalizeGatewayDownload(res, res.statusCode || 500, res.headers || {}, {
      ...ctx, abort: () => controller.abort()
    })
  } finally {
    controller.abort()
  }
}
