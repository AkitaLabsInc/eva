// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { $shellChoice } from '@/store/shell-variant'

import {
  $artworkChoice,
  $paintedArtwork,
  appearanceArtBucket,
  type Artwork,
  ARTWORK_CHOICE_KEY,
  ARTWORK_KEY,
  artworkForLaunch,
  ARTWORKS,
  chooseArtwork,
  installArtworkAttributes,
  setArtworkShown
} from './artwork'

describe('the launch rotation', () => {
  it('cycles through all nine Eva backgrounds in order', () => {
    let stored: unknown = null
    const seen: Artwork[] = []

    for (let index = 0; index <= ARTWORKS.length; index += 1) {
      const launch = artworkForLaunch(stored, `launch-${index}`)

      seen.push(launch.artwork)
      stored = JSON.parse(JSON.stringify(launch))
    }

    expect(seen).toEqual(['signal', 'orbit', 'terrain', 'niagara', 'aurora', 'ember', 'bloom', 'solstice', 'prism', 'signal'])
    expect(seen.slice(0, -1)).toEqual(ARTWORKS)
  })

  it('keeps the pick for every window of one launch', () => {
    const first = artworkForLaunch({ launch: 'old', artwork: 'signal' }, 'now')

    expect(first.artwork).toBe('orbit')
    expect(artworkForLaunch(first, 'now')).toEqual(first)
  })

  it('starts the cycle over from an unreadable record', () => {
    expect(artworkForLaunch({ launch: 'old', artwork: 'retired' }, 'now').artwork).toBe('signal')
    expect(artworkForLaunch('garbage', 'now').artwork).toBe('signal')
  })
})

describe('installArtworkAttributes', () => {
  let root: HTMLElement

  let dispose = () => {}

  beforeEach(() => {
    root = document.createElement('html')
    localStorage.clear()
    localStorage.setItem('hermes-boot-color-scheme', 'dark')
    // Rotation tests explicitly opt into launch rotation (null); fresh installs start with Signal.
    $artworkChoice.set(null)
  })

  afterEach(() => {
    dispose()
    $shellChoice.set(null)
    $artworkChoice.set('none')
    localStorage.clear()
  })

  it('starts a fresh install on Signal in either theme without touching the rotation', async () => {
    vi.resetModules()
    const fresh = await import('./artwork')
    const { $shellChoice: freshShell } = await import('@/store/shell-variant')
    freshShell.set(true)
    const disposeFresh = fresh.installArtworkAttributes(root)

    expect(fresh.$artworkChoice.get()).toBe('signal')
    expect(root.dataset.artworkDark).toBe('signal')
    expect(root.dataset.artworkLight).toBe('signal')
    expect(localStorage.getItem(ARTWORK_KEY)).toBeNull()
    disposeFresh()
    freshShell.set(null)
  })

  it('names the launch artwork for both themes before the first paint, and records the launch', () => {
    localStorage.setItem(ARTWORK_KEY, JSON.stringify({ launch: 'previous-launch', artwork: 'orbit' }))
    dispose = installArtworkAttributes(root)

    expect(root.dataset.artworkDark).toBe('terrain')
    expect(root.dataset.artworkLight).toBe('terrain')
    expect(JSON.parse(localStorage.getItem(ARTWORK_KEY) ?? 'null')).toMatchObject({ artwork: 'terrain' })
  })

  it('gives a second window of the same launch the same artwork', () => {
    dispose = installArtworkAttributes(root)
    const first = root.dataset.artworkDark
    const second = document.createElement('html')
    const disposeSecond = installArtworkAttributes(second)

    expect(second.dataset.artworkDark).toBe(first)
    disposeSecond()
  })

  it('advances in the theme the window opens in', () => {
    localStorage.setItem('hermes-boot-color-scheme', 'light')
    localStorage.setItem(ARTWORK_KEY, JSON.stringify({ launch: 'previous-launch', artwork: 'prism' }))
    dispose = installArtworkAttributes(root)

    expect(root.dataset.artworkLight).toBe('signal')
  })

  it('leaves classic windows without artwork and without touching the rotation', () => {
    $shellChoice.set(false)
    dispose = installArtworkAttributes(root)

    expect(root.dataset.artworkDark).toBeUndefined()
    expect(localStorage.getItem(ARTWORK_KEY)).toBeNull()

    $shellChoice.set(true)
    expect(root.dataset.artworkDark).toBe('signal')
    $shellChoice.set(false)
    expect(root.dataset.artworkDark).toBeUndefined()
  })

  it('paints a chosen artwork at once, in both themes, and keeps the choice', () => {
    dispose = installArtworkAttributes(root)
    chooseArtwork('terrain')

    expect(root.dataset.artworkDark).toBe('terrain')
    expect(root.dataset.artworkLight).toBe('terrain')
    expect($paintedArtwork.get()).toEqual('terrain')
    expect(localStorage.getItem(ARTWORK_CHOICE_KEY)).toBe('terrain')
  })

  it('beats the rotation on every later launch, which it leaves where it was', async () => {
    localStorage.setItem(ARTWORK_KEY, JSON.stringify({ launch: 'previous-launch', artwork: 'orbit' }))
    localStorage.setItem(ARTWORK_CHOICE_KEY, 'orbit')
    vi.resetModules()
    const fresh = await import('./artwork')
    const { $shellChoice: freshShell } = await import('@/store/shell-variant')
    freshShell.set(true)
    const disposeFresh = fresh.installArtworkAttributes(root)

    expect(root.dataset.artworkDark).toBe('orbit')
    expect(root.dataset.artworkLight).toBe('orbit')
    expect(JSON.parse(localStorage.getItem(ARTWORK_KEY) ?? 'null')).toEqual({
      launch: 'previous-launch',
      artwork: 'orbit'
    })
    disposeFresh()
    freshShell.set(null)
  })

  it('paints no artwork when it is turned off, in both themes, without spending a launch pick', () => {
    $artworkChoice.set('none')
    dispose = installArtworkAttributes(root)

    expect(root.dataset.artworkDark).toBe('none')
    expect(root.dataset.artworkLight).toBe('none')
    expect($paintedArtwork.get()).toEqual('none')
    expect(localStorage.getItem(ARTWORK_KEY)).toBeNull()
  })

  it('turns the artwork off and back on: on again, the launches rotate and survive reload', async () => {
    dispose = installArtworkAttributes(root)
    const launchPick = root.dataset.artworkDark

    setArtworkShown(false)
    expect(root.dataset.artworkDark).toBe('none')
    expect(localStorage.getItem(ARTWORK_CHOICE_KEY)).toBe('none')

    setArtworkShown(true)
    expect(root.dataset.artworkDark).toBe(launchPick)
    expect(localStorage.getItem(ARTWORK_CHOICE_KEY)).toBe('rotate')

    // Simulate reload: rotating preference must survive instead of snapping back to 'none'.
    vi.resetModules()
    const fresh = await import('./artwork')
    const { $shellChoice: freshShell } = await import('@/store/shell-variant')
    freshShell.set(true)
    const disposeFresh = fresh.installArtworkAttributes(root)

    expect(fresh.$artworkChoice.get()).toBe('rotate')
    expect(root.dataset.artworkDark).not.toBe('none')
    disposeFresh()
    freshShell.set(null)
  })
  it('replaces a retired wallpaper with Signal in both themes', async () => {
    localStorage.setItem(ARTWORK_CHOICE_KEY, 'ascend')
    vi.resetModules()
    const fresh = await import('./artwork')
    const { $shellChoice: freshShell } = await import('@/store/shell-variant')
    freshShell.set(true)
    const disposeFresh = fresh.installArtworkAttributes(root)

    expect(fresh.$artworkChoice.get()).toBe('signal')
    expect(root.dataset.artworkDark).toBe('signal')
    expect(root.dataset.artworkLight).toBe('signal')
    disposeFresh()
    freshShell.set(null)
  })
})

describe('appearanceArtBucket', () => {
  it('reads the rotating default (and a missing choice) as the default artwork', () => {
    expect(appearanceArtBucket('signal')).toBe('appearance_art_default')
    expect(appearanceArtBucket('rotate')).toBe('appearance_art_default')
    expect(appearanceArtBucket(null)).toBe('appearance_art_default')
    expect(appearanceArtBucket(undefined)).toBe('appearance_art_default')
  })

  it('separates a chosen artwork from no artwork at all', () => {
    expect(appearanceArtBucket('orbit')).toBe('appearance_art_custom')
    expect(appearanceArtBucket('terrain')).toBe('appearance_art_custom')
    expect(appearanceArtBucket('none')).toBe('appearance_art_none')
  })
})
