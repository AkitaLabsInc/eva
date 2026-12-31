import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

const openExternalLink = vi.hoisted(() => vi.fn())

vi.mock('@/lib/external-link', () => ({ openExternalLink }))

import { CatalogDeveloper } from './catalog-developer'

afterEach(() => {
  cleanup()
  openExternalLink.mockClear()
})

const PLUGIN_DOCS = 'https://github.com/AkitaLabsInc/eva/blob/main/apps/docs/content/en/developer-guide/plugins/index.md'
const SKILL_DOCS = 'https://github.com/AkitaLabsInc/eva/blob/main/apps/docs/content/en/developer-guide/creating-skills.md'
const SUBMIT_MOD = 'https://github.com/AkitaLabsInc/eva-market/issues/new?template=submit-mod.yml'

describe('CatalogDeveloper', () => {
  it('opens the Eva Market mod submission form', () => {
    render(<CatalogDeveloper kind="plugins" />)

    fireEvent.click(screen.getByRole('button', { name: /Submit Mod/ }))

    expect(openExternalLink).toHaveBeenCalledWith(SUBMIT_MOD)
  })

  it.each([
    ['plugins', PLUGIN_DOCS],
    ['skills', SKILL_DOCS]
  ] as const)('opens the %s developer guide', (kind, url) => {
    render(<CatalogDeveloper kind={kind} />)

    fireEvent.click(screen.getByRole('button', { name: /Developer Docs/ }))

    expect(openExternalLink).toHaveBeenCalledWith(url)
  })
})
