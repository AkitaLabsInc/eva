import { describe, expect, it } from 'vitest'

import { en } from '@/i18n/en'

import { backupPaletteEntries, backupSettingsHrefForLegacy } from './backup-palette'

describe('Backup entry points', () => {
  it('offers a file backup without a cloud transfer in Eva', () => {
    expect(backupPaletteEntries(en).map(entry => entry.id)).toEqual(['backup-agent'])
  })

  it('forwards the portal link to Settings, keeping the agent it names', () => {
    expect(backupSettingsHrefForLegacy("?agent=Sam's%20agent")).toBe('/settings?tab=backup&cloudAgent=Sam%27s+agent')
    expect(backupSettingsHrefForLegacy('')).toBe('/settings?tab=backup')
  })
})
