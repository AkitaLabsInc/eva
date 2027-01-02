import { useState } from 'react'

import { hermesApiAs } from '@/api/client'
import { Button } from '@/components/ui/button'
import { CopyButton } from '@/components/ui/copy-button'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import { refreshMemoryStatus } from '@/store/memory-status'

import { briefText, type LibraryScope, type SourceNode } from './source-map'

interface BriefProps {
  scope: LibraryScope
  sources: SourceNode[]
  title: string
  note: string
  onTitle: (title: string) => void
  onNote: (text: string) => void
  onRemove: (key: string) => void
  onClose: () => void
}

export function LibraryBrief({ scope, sources, title, note, onTitle, onNote, onRemove, onClose }: BriefProps) {
  const text = briefText(sources, note)
  const [pending, setPending] = useState(false)
  const [receipt, setReceipt] = useState<{ content: string; status: 'error' | 'saved' | 'duplicate' }>()
  const content = JSON.stringify([title.trim(), text])
  const state = receipt?.content === content ? receipt.status : undefined
  const ready = sources.length > 0 && title.trim() && note.trim() && text.length <= 8000
  async function save() {
    if (pending || !ready) {
      return
    }
    setPending(true)
    try {
      const result = await hermesApiAs<{ id: number; duplicate: boolean }>(
        { connectionId: scope.connectionId, profile: scope.profile },
        {
          method: 'POST',
          path: '/api/memory/library-note',
          body: { title: title.trim(), text }
        }
      )
      if (!Number.isSafeInteger(result?.id) || result.id < 1) {
        throw new Error('Missing save receipt')
      }
      setReceipt({ content, status: result.duplicate ? 'duplicate' : 'saved' })
      refreshMemoryStatus()
    } catch {
      setReceipt({ content, status: 'error' })
    } finally {
      setPending(false)
    }
  }

  return (
    <aside aria-label="Review brief" className="libmap-inspector">
      <div className="libmap-line">
        <h2>Brief for Eva</h2>
        <Button onClick={onClose} size="sm" variant="ghost">
          Back to map
        </Button>
      </div>
      <p>
        Only the text below goes into memory for <strong>{scope.profile}</strong>. Eva can recall it in later chats.
        Files and transcripts stay where they are.
      </p>
      <label>
        Title
        <Input maxLength={120} onChange={event => onTitle(event.target.value)} value={title} />
      </label>
      <label>
        What should Eva remember?
        <Textarea
          maxLength={3200}
          onChange={event => onNote(event.target.value)}
          placeholder="Record the decision, why it changed and what to check next."
          rows={4}
          value={note}
        />
      </label>
      <div className="libmap-choices">
        {sources.map(source => (
          <Button
            aria-label={'Remove ' + source.title}
            key={source.key}
            onClick={() => onRemove(source.key)}
            size="sm"
            variant="secondary"
          >
            <span>{source.title}</span> ×
          </Button>
        ))}
      </div>
      {sources.length ? (
        <>
          <details open>
            <summary>Review note · {text.length.toLocaleString()} / 8,000</summary>
            <pre>{text}</pre>
          </details>
          <div className="libmap-line">
            <CopyButton label="Copy brief" showLabel text={'# ' + title.trim() + '\n\n' + text} />
            <Button
              disabled={!ready || pending || state === 'saved' || state === 'duplicate'}
              onClick={() => void save()}
            >
              {pending ? 'Saving…' : 'Save to memory'}
            </Button>
          </div>
          {text.length > 8000 && <p role="alert">Shorten the note or remove a source before saving.</p>}
          {state === 'error' && (
            <p role="alert">
              Couldn’t confirm the save. Check that Eva Echo is enabled for this agent, or copy the brief.
            </p>
          )}
          {(state === 'saved' || state === 'duplicate') && (
            <p role="status">
              {state === 'duplicate' ? 'Already in memory.' : 'Saved to memory.'} Find this note by title in Memory.
            </p>
          )}
        </>
      ) : (
        <p>Choose a file, link or image on the map to add a source.</p>
      )}
    </aside>
  )
}
