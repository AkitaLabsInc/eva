import { globSync, readFileSync } from 'node:fs'
import { join } from 'node:path'

import { JSON_SCHEMA, load } from 'js-yaml'
import type { Plugin } from 'vite'

const REPO = 'AkitaLabsInc/eva'
const SOURCE = `https://github.com/${REPO}/blob/main`

function metadata(text: string) {
  return load(text, { schema: JSON_SCHEMA }) as Record<string, any> | undefined
}

function retiredSource(value: string = ''): boolean {
  return /(?:^|\/\/|\.)(?:nousresearch\.com|hermesagent\.com)\b|\/\/(?:www\.)?(?:github\.com|raw\.githubusercontent\.com)\/nousresearch\/|\/\/nousresearch\.github\.io/i.test(
    value
  )
}

/** Only public fields from reviewed pins belong in a renderer asset. */
function plugins(root: string) {
  const entries = []
  for (const path of globSync('plugin-catalog/*.yaml', { cwd: root }).sort()) {
    if (path.endsWith('removed.yaml')) {
      continue
    }
    const row = metadata(readFileSync(join(root, path), 'utf8'))
    if (!row?.name || !row.repo || !row.sha || retiredSource(row.repo)) {
      continue
    }
    const caps = row.capabilities ?? {}
    entries.push({
      name: row.name,
      title: row.title,
      description: row.description,
      repo: row.repo,
      sha: row.sha,
      subdir: row.subdir,
      tier: row.tier ?? 'community',
      category: row.category ?? 'desktop',
      maintainer: row.maintainer,
      version: row.version,
      requiresHermes: row.requires_hermes,
      platforms: row.platforms,
      docsUrl: retiredSource(row.docs_url) ? undefined : row.docs_url,
      image: retiredSource(row.image) ? undefined : row.image,
      screenshots: row.screenshots?.filter((url: string) => !retiredSource(url)),
      capabilities: {
        providesTools: caps.provides_tools,
        providesHooks: caps.provides_hooks,
        providesMiddleware: caps.provides_middleware,
        requiresEnv: caps.requires_env
      }
    })
  }
  return entries
}

/** Local skills and optional skills are shipped alongside the release. Never include user profiles. */
function skills(root: string) {
  const entries = []
  for (const dir of ['skills', 'optional-skills']) {
    for (const file of globSync('**/SKILL.md', { cwd: join(root, dir) }).sort()) {
      const parts = readFileSync(join(root, dir, file), 'utf8').split(/^---\s*$/m, 3)
      if (parts.length < 3) {
        continue
      }
      const row = metadata(parts[1]!)
      if (!row?.name) {
        continue
      }
      const path = file.replaceAll('\\', '/').slice(0, -'/SKILL.md'.length)
      const optional = dir === 'optional-skills'
      entries.push({
        name: row.name,
        description: row.description,
        category: path.split('/')[0],
        tags: row.metadata?.hermes?.tags ?? row.metadata?.eva?.tags ?? row.tags,
        author: row.author,
        license: row.license,
        platforms: row.platforms,
        version: row.version,
        envVars: row.prerequisites?.env_vars,
        commands: row.prerequisites?.commands,
        source: optional ? 'optional' : 'built-in',
        installIdentifier: optional ? `official/${path}` : `${REPO}/skills/${path}`,
        sourceUrl: `${SOURCE}/${dir}/${path}/SKILL.md`
      })
    }
  }
  return entries
}

/** Serve the same release-local catalogs in development and in packaged builds. */
export function catalogAssets(root: string): Plugin {
  const catalogs = new Map<string, (root: string) => unknown[]>([
    ['/plugins.json', plugins],
    ['/skills.json', skills]
  ])
  return {
    name: 'eva:catalogs',
    configureServer(server) {
      server.middlewares.use('/catalog', (req, res, next) => {
        const read = catalogs.get(req.url ?? '')
        if (!read) {
          return next()
        }
        res.setHeader('Content-Type', 'application/json')
        res.end(JSON.stringify(read(root)))
      })
    },
    generateBundle() {
      for (const [path, read] of catalogs) {
        this.emitFile({ type: 'asset', fileName: `catalog${path}`, source: JSON.stringify(read(root)) })
      }
    }
  }
}
