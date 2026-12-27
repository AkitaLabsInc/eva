#!/usr/bin/env node
// Compile in isolation. A portable build must never relink the developer's Electron installation.
import { execFileSync } from 'node:child_process'
import { copyFileSync, existsSync, linkSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { dirname, join, resolve } from 'node:path'
import { repoRoot } from './build/frontend-common.mjs'
import { productCurrent, sourceEntries } from './build/freshness.mjs'
import { lockImporters } from './build/pnpm-lock.mjs'
import { prepareNodeDependencies } from './build/node-deps.mjs'
import { buildTui } from './build/tui.mjs'
import { buildWeb } from './build/web.mjs'
import { buildWebapp } from './build/webapp.mjs'

const products = { tui: 'ui-tui/dist', web: 'hermes_cli/web_dist', webapp: 'apps/desktop/dist-webapp' }

function mirror(source) {
  const files = new Set()
  for (const product of Object.keys(products)) {
    for (const { name, kind } of sourceEntries(repoRoot, product)) {
      if (kind === 'directory') mkdirSync(join(source, name), { recursive: true })
      else files.add(name)
    }
  }
  const lock = readFileSync(join(repoRoot, 'pnpm-lock.yaml'), 'utf8')
  for (const workspace of Object.keys(lockImporters(lock))) files.add(join(workspace, 'package.json'))
  for (const name of files) {
    mkdirSync(dirname(join(source, name)), { recursive: true })
    copyFileSync(join(repoRoot, name), join(source, name))
  }
}

async function compile(source, output) {
  mirror(source)
  prepareNodeDependencies({
    source, workspaces: ['ui-tui', 'web', 'apps/desktop'], electron: false,
    env: { ...process.env, CI: '1', npm_config_ignore_scripts: 'true' },
  })
  await buildTui({ source, out: join(output, 'ui-tui') })
  await buildWeb({ source, icons: source, out: join(output, products.web) })
  await buildWebapp({ source, workspace: source, out: join(output, products.webapp) })
  for (const [product, path] of Object.entries(products)) {
    const out = join(output, path)
    if (!productCurrent({ source: repoRoot, product, out })) throw new Error('Stale build: ' + product)
    const file = join(out, 'hermes-build.json')
    const receipt = JSON.parse(readFileSync(file, 'utf8'))
    for (const item of receipt.inputs.prepared) {
      if (item.name !== 'icons' || item.path !== join(source, 'web/public')) throw new Error('Unexpected build input')
      item.path = 'web/public'
    }
    writeFileSync(file, JSON.stringify({ ...receipt, portable: true }) + '\n')
  }
}

const archive = resolve(process.argv[2] ?? join(repoRoot, '..', 'hermes-bsd-ui.tar.gz'))
if (existsSync(archive)) throw new Error('Choose a new output path. File already exists at ' + archive)
const work = mkdtempSync(join(tmpdir(), 'hermes-ui-'))
try {
  const output = join(work, 'out')
  await compile(join(work, 'source'), output)
  mkdirSync(dirname(archive), { recursive: true })
  const stage = mkdtempSync(join(dirname(archive), '.staging-ui-'))
  try {
    const file = join(stage, 'ui.tar.gz')
    execFileSync('tar', ['-czf', file, '-C', output, ...Object.values(products)])
    linkSync(file, archive)
  } finally {
    rmSync(stage, { recursive: true, force: true })
  }
  console.log('Built ' + archive)
} finally {
  rmSync(work, { recursive: true, force: true })
}
