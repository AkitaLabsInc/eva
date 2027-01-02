import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'

import { $focusedAgentOwner } from '@/store/focused-agent'

import { type MemorySnapshot, readMemory } from './data'

import { MemoryView } from './index'

vi.mock('@/store/focused-agent', async () => {
  const { atom } = await import('nanostores')
  return { $focusedAgentOwner: atom({ profile: 'iris', connectionId: 'remote' }) }
})
vi.mock('./data', async importOriginal => ({
  ...(await importOriginal<Record<string, unknown>>()),
  readMemory: vi.fn()
}))

function snapshot(title: string): MemorySnapshot {
  return {
    available: true,
    atlas: false,
    issues: [],
    limited: [],
    links: [],
    moments: [1, 2],
    entries: [
      { id: 'fact:launch:1', title, source: 'echo', at: 1, topics: [], excerpt: 'Launch plan', truncated: false }
    ]
  }
}

afterEach(() => {
  cleanup()
  vi.mocked(readMemory).mockReset()
})

it('switches time without replaying a late reply or preserving search across agents', async () => {
  const late = Promise.withResolvers<MemorySnapshot>()
  vi.mocked(readMemory)
    .mockResolvedValueOnce(snapshot('Current result'))
    .mockReturnValueOnce(late.promise)
    .mockResolvedValueOnce(snapshot('Earlier result'))
    .mockResolvedValueOnce(snapshot('Other agent'))
  render(<MemoryView />)
  await screen.findByRole('heading', { name: 'Current result' })
  fireEvent.change(screen.getByLabelText('Search memory'), { target: { value: 'signal' } })
  await waitFor(() =>
    expect(readMemory).toHaveBeenCalledWith({ profile: 'iris', connectionId: 'remote' }, 'signal', null)
  )
  fireEvent.change(screen.getByRole('slider'), { target: { value: '0' } })
  await screen.findByRole('heading', { name: 'Earlier result' })
  expect(readMemory).toHaveBeenLastCalledWith({ profile: 'iris', connectionId: 'remote' }, 'signal', 1)
  await act(async () => late.resolve(snapshot('Late reply')))
  expect(screen.queryByText('Late reply')).toBeNull()
  const owner = $focusedAgentOwner as unknown as { set(value: { profile: string; connectionId: string }): void }
  act(() => owner.set({ profile: 'iris', connectionId: 'local' }))
  expect(screen.queryByText('Earlier result')).toBeNull()
  await screen.findByRole('heading', { name: 'Other agent' })
  expect(readMemory).toHaveBeenLastCalledWith({ profile: 'iris', connectionId: 'local' }, '', null)
})
