// Render quanta need not divide a speech frame. Keep both captures on the same sample clock.
declare abstract class AudioWorkletProcessor {
  readonly port: MessagePort
}
declare const sampleRate: number
declare function registerProcessor(name: string, processor: typeof AudioWorkletProcessor): void

class VoiceFrameProcessor extends AudioWorkletProcessor {
  private readonly length = Math.round(sampleRate / 50)
  private frame: Float32Array[] = []
  private used = 0

  process(inputs: Float32Array[][]): boolean {
    const channels = inputs[0]
    if (!channels?.length) {
      return true
    }

    let at = 0
    while (at < channels[0].length) {
      if (this.frame.length !== channels.length) {
        this.frame = channels.map(() => new Float32Array(this.length))
        this.used = 0
      }
      const count = Math.min(this.length - this.used, channels[0].length - at)
      for (let i = 0; i < channels.length; i++) {
        this.frame[i].set(channels[i].subarray(at, at + count), this.used)
      }
      this.used += count
      at += count
      if (this.used === this.length) {
        this.port.postMessage(this.frame, this.frame.map(channel => channel.buffer))
        this.frame = []
        this.used = 0
      }
    }
    return true
  }
}

registerProcessor('eva-voice-frame', VoiceFrameProcessor)
export {}
