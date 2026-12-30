/** Window-local pressure signal for bulk operations. An abrupt disconnect expires by itself. */
let voiceUntil = -Infinity

export function noteVoiceTraffic(): void {
  voiceUntil = performance.now() + 2_000
}

export function voiceTrafficActive(): boolean {
  return performance.now() < voiceUntil
}

/** One timing per stage, without audio, user content, URLs or profile identifiers. */
export class LiveTiming {
  private startAt = 0
  private stages = new Set<string>()
  constructor(private readonly engine: string) {}

  start() {
    this.startAt = performance.now()
    this.stages.clear()
    noteVoiceTraffic()
  }

  mark(stage: 'ready' | 'first_mic_send' | 'first_audio' | 'mic_ready') {
    noteVoiceTraffic()
    if (this.stages.has(stage)) {
      return
    }
    this.stages.add(stage)
    const ms = Math.round(performance.now() - this.startAt)
    console.warn(`[voice-timing] engine=${this.engine} call_start→${stage}=${ms}ms`)
  }
}

/** Seconds on the AudioContext clock. Only an underrun can insert new silence. */
export class PlayoutBuffer {
  private lead = 0.02

  start(now: number, end: number): number {
    if (!end || now - end > 0.25) {
      this.lead = 0.02
    } else if (end >= now) {
      this.lead = Math.max(0.02, this.lead * 0.98)
      return end
    } else {
      this.lead = Math.min(0.1, this.lead + Math.max(0.01, now - end))
    }
    return now + this.lead
  }
}
