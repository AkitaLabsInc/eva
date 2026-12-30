import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'

import { CatalogCard } from './catalog-card'
import { type CatalogEntry, parseCatalog } from './catalog-data'

const entry = {
  id: 'plugins:demo',
  name: 'demo',
  description: 'A demo plugin',
  overview: '',
  category: '',
  categoryLabel: '',
  source: 'community',
  author: '',
  identifier: 'demo',
  repo: '',
  sha: '',
  subdir: '',
  version: '',
  requiresHermes: '',
  tags: [],
  platforms: [],
  requirements: [],
  tools: [],
  hooks: [],
  sourceUrl: null,
  docsUrl: null,
  imageUrl: null
} as unknown as CatalogEntry

afterEach(cleanup)

// No author, or one that only repeats the badge in another case: the source is named once either way.
it.each([
  ['default', ''],
  ['compact', ''],
  ['default', 'community'],
  ['compact', 'Community']
] as const)('a %s card with author %j names its source once, on the badge', (variant, author) => {
  render(
    <CatalogCard
      accentIndex={0}
      action={null}
      entry={{ ...entry, author }}
      onCategory={() => {}}
      onOpen={() => {}}
      onSearch={() => {}}
      onTag={() => {}}
      variant={variant}
    />
  )

  expect(screen.getAllByText(/^community$/i)).toHaveLength(1)
})

it('a card whose author is a real publisher keeps the author line beside the source badge', () => {
  render(
    <CatalogCard
      accentIndex={0}
      action={null}
      entry={{ ...entry, author: 'Jane Doe' }}
      onCategory={() => {}}
      onOpen={() => {}}
      onSearch={() => {}}
      onTag={() => {}}
    />
  )

  expect(screen.getAllByText('Jane Doe')).toHaveLength(1)
  expect(screen.getAllByText('Community')).toHaveLength(1)
})

it('opens the original pinned package when its market title differs from the install key', () => {
  const row = {
    name: 'hermes-daily-log',
    title: 'Daily Notes for Hermes',
    tier: 'community',
    maintainer: 'Notebook Maintainer',
    repo: 'https://github.com/example/hermes-daily-log',
    subdir: 'plugins/daily-log',
    sha: 'b'.repeat(40),
    requiresHermes: '>=0.19'
  }
  const [plugin] = parseCatalog('plugins', [row])
  const open = vi.fn()

  render(
    <CatalogCard
      accentIndex={0}
      action={null}
      entry={plugin}
      onCategory={() => {}}
      onOpen={open}
      onSearch={() => {}}
      onTag={() => {}}
    />
  )

  fireEvent.click(screen.getByRole('button', { name: 'Daily Notes' }))
  expect(screen.getByText(row.maintainer)).toBeTruthy()
  expect(open).toHaveBeenCalledWith(expect.objectContaining({
    name: row.name, identifier: row.name, repo: row.repo, subdir: row.subdir, sha: row.sha, requiresHermes: row.requiresHermes
  }))
})
