import { hermesApiAs } from '@/api/client'
import type { FocusedAgentOwner } from '@/store/focused-agent'

export type Source = 'echo' | 'atlas'

export interface MemoryEntry {
  id: string
  source: Source
  title: string
  at: number
  topics: string[]
  excerpt: string
  truncated: boolean
  filename?: string
  slot?: string | null
  version?: number | null
  origin?: string | null
}

export interface Link {
  from: string
  to: string
}

export interface MemorySnapshot {
  available: true
  entries: MemoryEntry[]
  links: Link[]
  moments: number[]
  atlas: boolean
  limited: Source[]
  issues: Source[]
}

export type MemoryResult = MemorySnapshot | { available: false }

export function readMemory(owner: FocusedAgentOwner, query: string, at: number | null) {
  return hermesApiAs<MemoryResult>(owner, {
    path: '/api/memory/browse',
    method: 'POST',
    body: { query, at }
  })
}

export const sourceLabel = { echo: 'Echo', atlas: 'Atlas' }

export function dateLabel(at: number, precise = false) {
  const date = new Date(at * 1000)

  if (!Number.isFinite(date.getTime())) {
    return 'Undated'
  }

  return precise
    ? date.toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'medium', timeZone: 'UTC' }) + ' UTC'
    : date.toLocaleDateString(undefined, { dateStyle: 'medium', timeZone: 'UTC' })
}
