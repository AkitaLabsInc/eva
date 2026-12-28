import processorUrl from './voice-frame-processor.ts?worker&url'

export interface MicCapture {
  disconnect(): void
}

export const FRAME_MS = 20

/** The processor writes only to its port. Its silent output keeps the graph live. */
export async function captureFrames(
  context: AudioContext,
  source: AudioNode,
  channels: number,
  accept: (samples: Float32Array[]) => void
): Promise<MicCapture> {
  if (context.audioWorklet?.addModule && typeof AudioWorkletNode === 'function') {
    let node: AudioWorkletNode | undefined
    try {
      await context.audioWorklet.addModule(processorUrl)
      node = new AudioWorkletNode(context, 'eva-voice-frame', {
        channelCount: channels,
        channelCountMode: 'explicit',
        channelInterpretation: channels === 1 ? 'speakers' : 'discrete',
        outputChannelCount: [1]
      })
      const active = node
      active.port.onmessage = event => accept(event.data)
      source.connect(active)
      active.connect(context.destination)
      return {
        disconnect() {
          active.port.onmessage = null
          active.port.close()
          active.disconnect()
        }
      }
    } catch {
      node?.port.close()
      node?.disconnect()
      // Older hosts and non-secure browser contexts can still capture with a short callback.
    }
  }

  const processor = context.createScriptProcessor(512, channels, 1)
  processor.onaudioprocess = event => {
    accept(Array.from({ length: channels }, (_, i) => event.inputBuffer.getChannelData(i)))
  }
  source.connect(processor)
  processor.connect(context.destination)
  return {
    disconnect() {
      processor.onaudioprocess = null
      processor.disconnect()
    }
  }
}
