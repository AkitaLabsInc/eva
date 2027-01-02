import { expect, it } from 'vitest'

import type { IndexedChat } from '../artifacts/item-index-snapshot'

import { briefText, buildSourceMap, libraryScopes, sourceLocation } from './source-map'

function chat(key: string, profile = 'luna', connectionId = 'studio'): IndexedChat {
  return {
    key,
    profile,
    connectionId,
    sessionId: key,
    title: 'Review ' + key,
    lastActive: 1,
    updatedAt: 1,
    marker: null,
    items: ['/work/plan.md', '/work/plan.md', 'plan.md'].map((value, i) => ({
      id: key + i,
      kind: 'file',
      value,
      href: value,
      label: 'plan.md',
      timestamp: 1,
      sessionId: key,
      sessionTitle: key,
      profile
    }))
  }
}

it('links each chat once and never joins relative paths, other agents or other connections', () => {
  const groups = libraryScopes({ a: chat('a'), b: chat('b'), c: chat('c', 'moon'), d: chat('d', 'luna', 'other') })
  expect(groups).toHaveLength(3)
  const map = buildSourceMap(groups[0]!)
  expect(map.size).toBe(5)
  expect(map.get('source:/work/plan.md')?.peers).toEqual(['chat:a', 'chat:b'])
  expect(map.get('chat:a')?.peers).toHaveLength(2)
})

it('keeps private URL fields and inline bytes out of the brief, even when labels repeat the URL', () => {
  const row = chat('a')
  const items = [
    'https://reader:secret@site.test/guide?signature=sensitive#secret',
    'data:image/png;base64,sensitive'
  ].map((value, i) => ({ ...row.items[i]!, label: value, value }))
  const map = buildSourceMap(libraryScopes({ a: { ...row, items } })[0]!)
  const brief = briefText(
    [...map.values()].filter(node => node.item),
    'See guide'
  )
  expect(brief).toContain('https://site.test/guide')
  expect(brief).not.toMatch(/secret|sensitive|reader|signature|base64/)
  expect(sourceLocation('//reader:secret@site.test/report?token=123')).toBe('https://site.test/report')
})
