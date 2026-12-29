// data-paths.mjs — the path-resolution core, shared by the desktop app
// (via data-paths.ts, a typed re-export) and the CI smoke driver (which runs
// under Node's type-stripping and therefore cannot import the app's
// extensionless TypeScript directly). No Electron imports here; only Node built-ins.
//
// data-paths.ts re-exports these names and adds the TypeScript-facing
// `HermesHomeOptions` interface. Keep the two in lockstep: every behavior in
// this file is exercised by data-paths.test.ts through the re-export.

import { statSync } from 'node:fs'
import path from 'node:path'

/** A HERMES_HOME rooted inside a `profiles/` directory names the profile's
 * parent (the home), not the profile directory itself. */
function normalizeHermesHomeRoot(hermesHome, pathModule, home) {
  const tilde = hermesHome === '~' || hermesHome.startsWith('~/') || (pathModule === path.win32 && hermesHome.startsWith('~\\'))
  const resolved = tilde ? pathModule.resolve(home, hermesHome.slice(2)) : pathModule.resolve(hermesHome)
  const parent = pathModule.dirname(resolved)
  if (pathModule.basename(parent).toLowerCase() === 'profiles') {
    return pathModule.dirname(parent)
  }
  return resolved
}

function isDirectory(directory) {
  try {
    return statSync(directory).isDirectory()
  } catch {
    return false
  }
}

export function platformDefaultHermesHome(home, env = process.env, platform = process.platform, directoryExists = isDirectory) {
  const suffix = env.HERMES_DATA_DIR_SUFFIX || ''
  const windows = platform === 'win32'
  const paths = windows ? path.win32 : path.posix
  const base = windows ? (env.LOCALAPPDATA || '').trim() || paths.join(home, 'AppData', 'Local') : home
  const current = paths.join(base, windows ? 'eva' : '.eva') + suffix
  const legacy = paths.join(base, windows ? 'hermes' : '.hermes') + suffix

  return !directoryExists(current) && directoryExists(legacy) ? legacy : current
}

export function resolveDesktopUserData(defaultPath, env = process.env) {
  return env.HERMES_DESKTOP_USER_DATA_DIR
    ? path.resolve(env.HERMES_DESKTOP_USER_DATA_DIR)
    : defaultPath + (env.HERMES_DATA_DIR_SUFFIX || '')
}

export function resolveDesktopHermesHome({ home, env = process.env, platform = process.platform, directoryExists = isDirectory, readWindowsHome = () => null }) {
  const paths = platform === 'win32' ? path.win32 : path.posix
  const explicit = env.HERMES_HOME?.trim() || env.EVA_HOME?.trim()
  if (explicit) {
    return normalizeHermesHomeRoot(explicit, paths, home)
  }
  // Fresh-install rehearsals must not touch the real Hermes home.
  if (env.HERMES_DESKTOP_USER_DATA_DIR) {
    return paths.join(paths.resolve(env.HERMES_DESKTOP_USER_DATA_DIR), 'hermes-home')
  }
  if (platform === 'win32' && env.HERMES_HOME === undefined) {
    // Explorer can miss setx changes. An explicit empty value opts out of that fallback.
    const registryHome = readWindowsHome()
    if (registryHome) {
      return normalizeHermesHomeRoot(registryHome, paths, home)
    }
  }
  const defaultHome = platformDefaultHermesHome(home, env, platform, directoryExists)
  // Keep the legacy migration for ordinary installs, not isolated suffix runs.
  if (platform === 'win32' && !env.HERMES_DATA_DIR_SUFFIX) {
    const legacy = paths.join(home, '.hermes')
    if (!directoryExists(defaultHome) && directoryExists(legacy)) {
      return legacy
    }
  }
  return defaultHome
}
