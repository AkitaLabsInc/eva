// The redesigned shell paints the same selection across all panes. Only an explicit
// rotation advances it between launches. The images live in portal-artwork.css.
import { randomUuid } from '@hermes/shared'
import { atom, computed } from 'nanostores'

import { persistentAtom } from '@/lib/persisted'
import { readJson, writeJson } from '@/lib/storage'
import { $portalShell } from '@/store/shell-variant'

export const ARTWORKS = [
  'signal',
  'orbit',
  'terrain',
  'niagara',
  'aurora',
  'ember',
  'bloom',
  'solstice',
  'prism',
  'gilt',
  'argent',
  'vesper',
  'neon',
  'phosphor',
  'cipher',
  'vigil',
  'carbon',
  'obsidian',
  'glass'
] as const
const DEFAULT_ARTWORK = ARTWORKS[0]

export type Artwork = (typeof ARTWORKS)[number]

export interface ArtworkLaunch {
  launch: string
  artwork: Artwork
}

const isArtwork = (value: unknown): value is Artwork => ARTWORKS.includes(value as Artwork)

/** No artwork: the ground colour and the panels' grain alone. A choice, never part of the cycle. */
export const NO_ARTWORK = 'none'

/** Explicit opt-in to rotating launch artworks (persisted so turning the switch ON survives reload). */
export const ROTATE_ARTWORK = 'rotate'

export type ArtworkChoice = Artwork | typeof NO_ARTWORK
export type StoredArtworkChoice = ArtworkChoice | typeof ROTATE_ARTWORK

/** The three background states telemetry reports, daily-unique: the default or rotating artwork,
 *  another selection, or none. */
export type AppearanceArtBucket = 'appearance_art_custom' | 'appearance_art_default' | 'appearance_art_none'

export function appearanceArtBucket(choice: StoredArtworkChoice | null | undefined): AppearanceArtBucket {
  if (choice === NO_ARTWORK) {
    return 'appearance_art_none'
  }

  return choice && choice !== ROTATE_ARTWORK && choice !== DEFAULT_ARTWORK && isArtwork(choice)
    ? 'appearance_art_custom'
    : 'appearance_art_default'
}

/** New installs start with Signal. Stored choices include a plain canvas and
 *  ROTATE_ARTWORK / null when the user explicitly re-enables rotating launches via Settings' switch. */
export const ARTWORK_CHOICE_KEY = 'hermes.desktop.portalArtwork.v1'

export const $artworkChoice = persistentAtom<StoredArtworkChoice | null>(ARTWORK_CHOICE_KEY, DEFAULT_ARTWORK, {
  decode: raw => (raw === NO_ARTWORK || raw === ROTATE_ARTWORK || isArtwork(raw) ? raw : DEFAULT_ARTWORK),
  encode: value => value
})

export function chooseArtwork(artwork: Artwork): void {
  $artworkChoice.set(artwork)
}

/** Settings' artwork switch. Off paints none; on again persists rotating launches across reloads
 *  (the welcome's "Make it yours" is where one artwork is picked for good). */
export function setArtworkShown(shown: boolean): void {
  $artworkChoice.set(shown ? ROTATE_ARTWORK : NO_ARTWORK)
}
export const $paintedArtwork = atom<ArtworkChoice | null>(null)

/** Windows from the same launch share a selection. A retired selection starts a fresh cycle. */
export function artworkForLaunch(stored: unknown, launch: string): ArtworkLaunch {
  const previous = stored as Partial<ArtworkLaunch> | null
  const artwork = isArtwork(previous?.artwork) ? previous.artwork : null

  if (artwork && previous?.launch === launch) {
    return { launch, artwork }
  }

  const next = artwork ? ARTWORKS.indexOf(artwork) + 1 : 0

  return { launch, artwork: ARTWORKS[next % ARTWORKS.length] ?? DEFAULT_ARTWORK }
}

/** Per device, not a shared preference: each machine and browser keeps its own rotation. */
export const ARTWORK_KEY = 'hermes.desktop.artwork.v1'

/** Native windows share their main process's launch id; in a browser every page load is a launch. */
const LAUNCH_ID = window.hermesDesktop?.launchId ?? randomUuid()

/** Mirrors the artwork onto `<html data-artwork-dark/-light>` before the first paint, so a theme
 *  switch is a class flip with nothing to decide: the person's choice, else the launch's pick, made
 *  the first time this window renders the redesign without a choice. Classic windows
 *  get none; the transparent HUD has no canvas to show its pick on. */
export function installArtworkAttributes(root: HTMLElement = document.documentElement): () => void {
  let launchPick: Artwork | null = null

  const launchArtwork = (): Artwork => {
    if (launchPick === null) {
      const launch = artworkForLaunch(readJson(ARTWORK_KEY), LAUNCH_ID)

      writeJson(ARTWORK_KEY, launch)
      launchPick = launch.artwork
    }

    return launchPick
  }

  return computed([$portalShell, $artworkChoice], (portal, choice) => ({ portal, choice })).subscribe(
    ({ choice, portal }) => {
      if (!portal) {
        delete root.dataset.artworkDark
        delete root.dataset.artworkLight
        $paintedArtwork.set(null)

        return
      }

      const pick = choice === null || choice === ROTATE_ARTWORK ? launchArtwork() : choice
      root.dataset.artworkDark = pick
      root.dataset.artworkLight = pick
      $paintedArtwork.set(pick)
    }
  )
}
