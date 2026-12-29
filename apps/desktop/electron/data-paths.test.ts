import assert from 'node:assert/strict'
import { exec as execCallback } from 'node:child_process'
import { mkdir, mkdtemp, rm, writeFile } from 'node:fs/promises'
import os from 'node:os'
import path from 'node:path'
import { promisify } from 'node:util'

import { afterEach, test, vi } from 'vitest'

import { platformDefaultHermesHome, resolveDesktopHermesHome, resolveDesktopUserData } from './data-paths'
import { readRemoteInstallId } from './remote-lifecycle'
import { controlSocketPath } from './ssh-connection'

afterEach((): void => {
  vi.unstubAllEnvs()
})

test.skipIf(process.platform === 'win32')('local SSH sockets use the suffixed default root', (): void => {
  vi.stubEnv('HERMES_DATA_DIR_SUFFIX', 'magic-test')
  const socket: string = controlSocketPath('user', 'host', 22)

  assert.equal(path.dirname(socket), path.join(platformDefaultHermesHome(os.homedir()), 'desktop-ssh'))
})

test('default data roots append the suffix literally on each platform', (): void => {
  for (const platform of ['linux', 'darwin', 'win32'] as const) {
    const paths: typeof path = platform === 'win32' ? path.win32 : path.posix
    const home: string = platform === 'win32' ? 'C:\\Users\\test' : '/home/test'
    const local: string = paths.join(home, 'AppData', 'Local')
    const userData: string = paths.join(home, 'app-data', 'Hermes')
    const base: string = platform === 'win32' ? paths.join(local, 'eva') : paths.join(home, '.eva')
    const legacy: string = platform === 'win32' ? paths.join(local, 'hermes') : paths.join(home, '.hermes')

    for (const suffix of ['', '-asdfasdf', 'magic-test', ' spaced ']) {
      const env: NodeJS.ProcessEnv = { LOCALAPPDATA: local, HERMES_DATA_DIR_SUFFIX: suffix }

      assert.equal(platformDefaultHermesHome(home, env, platform, () => false), base + suffix)
      assert.equal(resolveDesktopUserData(userData, env), userData + suffix)
      const resolve = (...existing: string[]): string =>
        resolveDesktopHermesHome({ home, env, platform, directoryExists: dir => existing.includes(dir) })

      assert.equal(resolve(), base + suffix)
      assert.equal(resolve(legacy + suffix), legacy + suffix)
      assert.equal(resolve(legacy + suffix, base + suffix), base + suffix)
      if (suffix) {
        assert.equal(resolve(legacy), base + suffix)
      }
    }
  }
})

test('explicit homes and userData retain precedence, and suffixed Windows homes never use legacy state', (): void => {
  const home: string = '/home/test'

  const env: NodeJS.ProcessEnv = {
    HERMES_DATA_DIR_SUFFIX: 'magic-test',
    HERMES_HOME: '/explicit/home',
    EVA_HOME: '~/alias/profiles/work',
    HERMES_DESKTOP_USER_DATA_DIR: '/explicit/electron'
  }

  assert.equal(resolveDesktopUserData('/default/electron', env), path.resolve(env.HERMES_DESKTOP_USER_DATA_DIR!))
  assert.equal(resolveDesktopHermesHome({ home, env, platform: 'linux' }), env.HERMES_HOME)
  delete env.HERMES_HOME
  assert.equal(resolveDesktopHermesHome({ home, env, platform: 'linux' }), '/home/test/alias')
  delete env.EVA_HOME
  assert.equal(resolveDesktopHermesHome({ home, env, platform: 'linux' }), '/explicit/electron/hermes-home')

  const windowsHome: string = 'C:\\Users\\test'
  const windowsEnv: NodeJS.ProcessEnv = { HERMES_DATA_DIR_SUFFIX: 'magic-test' }
  const expected: string = path.win32.join(windowsHome, 'AppData', 'Local', 'evamagic-test')

  assert.equal(
    resolveDesktopHermesHome({
      home: windowsHome,
      env: windowsEnv,
      platform: 'win32',
      directoryExists: (): boolean => true
    }),
    expected
  )
  assert.equal(
    resolveDesktopHermesHome({
      home: windowsHome,
      env: windowsEnv,
      platform: 'win32',
      readWindowsHome: (): string => 'C:\\custom'
    }),
    'C:\\custom'
  )
})

test.skipIf(process.platform === 'win32')('remote identity follows the installed home for this channel', async () => {
  const exec = promisify(execCallback)
  const home = await mkdtemp(path.join(os.tmpdir(), 'eva-home-'))
  const env = { HOME: home, HERMES_DATA_DIR_SUFFIX: '-test' }
  const ssh = { exec: async (command: string) => (await exec(command, { env })).stdout }

  try {
    for (const [name, id] of [['.hermes-test', 'a'.repeat(32)], ['.eva-test', 'b'.repeat(32)]]) {
      const root = path.join(home, name)

      await mkdir(root)
      await writeFile(path.join(root, 'install_id'), id)
      assert.equal(await readRemoteInstallId(ssh), id)
    }
  } finally {
    await rm(home, { recursive: true, force: true })
  }
})
