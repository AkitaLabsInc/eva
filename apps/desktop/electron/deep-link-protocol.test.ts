import assert from 'node:assert/strict'

import { test } from 'vitest'

import { deepLinkSchemes, extractDeepLink, handleLaunchDeepLink, registerDeepLinkProtocol } from './deep-link-protocol'

function run(env: NodeJS.ProcessEnv, defaultApp = true) {
  const calls: unknown[][] = []
  const log: string[] = []
  registerDeepLinkProtocol({
    app: { setAsDefaultProtocolClient: (...args: unknown[]) => { calls.push(args);

 return true } },
    protocol: 'hermes',
    env,
    defaultApp,
    argv: ['/electron', '.'],
    execPath: '/electron',
    resolve: entry => `/checkout/${entry}`,
    log: line => log.push(line)
  })

  return { calls, log }
}

test('the E2E/dev guard leaves the OS hermes:// handler untouched; normal launches still register', () => {
  const skipped = run({ HERMES_DESKTOP_SKIP_PROTOCOL_REGISTRATION: '1' })
  assert.deepEqual(skipped.calls, [])
  assert.match(skipped.log.join('\n'), /registration skipped/)

  assert.deepEqual(run({}).calls, [['hermes', '/electron', ['/checkout/.']]])
  assert.deepEqual(run({}, false).calls, [['hermes']])
})

function launch(url: string, ready = true) {
  let activated = 0
  const handled = handleLaunchDeepLink(url, ['hermes-dev', 'hermes'], { ready, activate: () => { activated += 1 } })

  return { handled, activated }
}

test('hermes://launch only focuses the app, whatever it carries, malformed tails included', () => {
  for (const url of ['hermes://launch', 'hermes://launch/', 'hermes://launch/chat/new?prompt=rm%20-rf', 'hermes://launch/%', 'hermes-dev://launch?x=1']) {
    assert.deepEqual(launch(url), { handled: true, activated: 1 }, url)
  }

  // A window still booting reveals itself; the link is consumed without an early show.
  assert.deepEqual(launch('hermes://launch', false), { handled: true, activated: 0 })

  for (const url of ['hermes://', 'hermes://open/launch', 'hermes://plugin/install?repo=launch', 'hermes://launcher', 'hermes://close-preview', 'other://launch', 'not a url']) {
    assert.deepEqual(launch(url), { handled: false, activated: 0 }, url)
  }
})

test('Eva and Hermes links arrive through the same launch path, with dev handlers kept separate', () => {
  const release = deepLinkSchemes(false)
  const dev = deepLinkSchemes(true)
  assert.deepEqual(release.register, ['eva', 'hermes'])
  assert.deepEqual(dev.register, ['eva-dev', 'hermes-dev'])

  for (const scheme of [...release.register, ...dev.register]) {
    const url = `${scheme}://skill/install?identifier=official%2Fmedia%2Fpodcast-studio`
    assert.equal(extractDeepLink(['app', url], release.accept), scheme.endsWith('-dev') ? null : url)
    assert.equal(extractDeepLink(['app', url], dev.accept), url)
  }
  assert.equal(extractDeepLink(['app', 'other://launch'], dev.accept), null)
})
