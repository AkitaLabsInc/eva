interface NetworkHints {
  downlink?: number
  effectiveType?: string
  rtt?: number
  saveData?: boolean
}

interface ScreenSettings {
  qualityLevel: number
  compressionLevel: number
}

function constrained(): boolean {
  const link = (navigator as Navigator & { connection?: NetworkHints }).connection
  return Boolean(link && (link.saveData || link.effectiveType?.endsWith('2g') ||
    (link.downlink !== undefined && link.downlink < 2) || (link.rtt ?? 0) > 300))
}

/** Leave codec selection to noVNC, which tests the browser's H.264 decoder before
 * advertising it. Only change the quality hints when the bandwidth budget changes. */
export function adaptScreenQuality(client: ScreenSettings, realtime: () => boolean): () => void {
  let quiet = 3
  const update = () => {
    const limited = constrained()
    const quality = limited ? 3 : realtime() ? 5 : 7
    // Require three quiet samples before increasing bandwidth again.
    if (quality > client.qualityLevel && ++quiet < 3) {
      return
    }
    quiet = 0
    const compression = limited ? 5 : 2
    if (client.qualityLevel !== quality) {
      client.qualityLevel = quality
    }
    if (client.compressionLevel !== compression) {
      client.compressionLevel = compression
    }
  }
  update()
  const timer = globalThis.setInterval(update, 1000)
  return () => globalThis.clearInterval(timer)
}
