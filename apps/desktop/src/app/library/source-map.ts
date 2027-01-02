// Eva Library · Project direction by Shaun Ollivierre, CEO of Akita Labs Inc.
// A link records an actual chat reference. Similar labels alone cannot establish provenance.
import { artifactIdentity, type ArtifactRecord } from '../artifacts/artifact-utils'
import type { IndexedChat } from '../artifacts/item-index-snapshot'

export const BRIEF_LIMIT = 8
export const PAGE_SIZE = 6

export interface SourceNode {
  key: string
  title: string
  detail: string
  kind: 'chat' | ArtifactRecord['kind']
  chat: IndexedChat
  item?: ArtifactRecord
  peers: string[]
}

export interface LibraryScope {
  key: string
  connectionId: string
  profile: string
  chats: IndexedChat[]
}

export function libraryScopes(chats: Record<string, IndexedChat>): LibraryScope[] {
  const groups = new Map<string, LibraryScope>()
  for (const chat of Object.values(chats)
    .filter(c => c.items.length)
    .sort((a, b) => b.lastActive - a.lastActive)) {
    const { connectionId, profile } = chat
    const key = JSON.stringify([connectionId, profile])
    const scope = groups.get(key) ?? { key, connectionId, profile, chats: [] as IndexedChat[] }
    scope.chats.push(chat)
    groups.set(key, scope)
  }

  return [...groups.values()]
}

const oneLine = (value: string) => value.replace(/\p{Cc}/gu, ' ').trim()

// Do not turn a signed download, credentials or a pasted inline image into durable memory.
export function sourceLocation(value: string): string {
  if (/^(?:data|blob):/i.test(value)) {
    return 'Inline image'
  }
  if (/^(?:https?:|\/\/[^/]*@)/i.test(value)) {
    try {
      const url = new URL(value.startsWith('//') ? 'https:' + value : value)
      return (url.origin + url.pathname).slice(0, 480)
    } catch {
      return 'Web link'
    }
  }
  return oneLine(value.split(/[?#]/)[0] ?? '').slice(0, 480)
}

const referenceTitle = (value: string) =>
  oneLine(value)
    .replace(/(?:https?:\/\/|\/\/[^/\s]*@|(?:data|blob):)[^\s]*/gi, sourceLocation)
    .slice(0, 120)

function sourceTitle(item: ArtifactRecord, detail: string) {
  const label = referenceTitle(item.label)
  if (!label || /^(data|blob|https?):/i.test(label) || label === item.value) {
    return detail.split(/[\\/]/).filter(Boolean).pop() || detail || item.kind
  }
  return label.split(/[?#]/)[0]?.slice(0, 120) || item.kind
}

export function buildSourceMap(scope: LibraryScope): Map<string, SourceNode> {
  // One node per source within an owner, with a single edge per referencing chat.
  // Keep the newest record for actions, without a quadratic file-to-file expansion.
  const nodes = new Map<string, SourceNode>()
  for (const chat of scope.chats) {
    if (chat.profile !== scope.profile || chat.connectionId !== scope.connectionId) {
      continue
    }
    const center: SourceNode = {
      key: 'chat:' + chat.key,
      kind: 'chat',
      title: referenceTitle(chat.title) || 'Untitled chat',
      detail: chat.profile,
      chat,
      peers: []
    }
    nodes.set(center.key, center)
    const seen = new Set<string>()
    for (const [index, item] of chat.items.entries()) {
      const inline = /^(?:data|blob):/i.test(item.value)
      const path = inline ? '' : artifactIdentity(item.value)
      // A relative path may resolve to different projects even under a single profile.
      const global = !inline && /^(?:https?:|\/|[a-z]:[\\/]|~[\\/]|\\\\)/i.test(path)
      const key = global
        ? 'source:' + path
        : JSON.stringify([chat.key, inline ? ['inline', index, item.timestamp] : path])
      let node = nodes.get(key)
      if (!node || item.timestamp > (node.item?.timestamp ?? 0)) {
        const detail = sourceLocation(item.value)
        node = { key, title: sourceTitle(item, detail), detail, kind: item.kind, chat, item, peers: node?.peers ?? [] }
        nodes.set(key, node)
      }
      if (!seen.has(key)) {
        seen.add(key)
        center.peers.push(key)
        node.peers.push(center.key)
      }
    }
  }
  for (const node of nodes.values()) {
    if (node.kind === 'chat') {
      node.peers.sort((a, b) => (nodes.get(b)?.peers.length ?? 0) - (nodes.get(a)?.peers.length ?? 0))
    }
  }
  return nodes
}

export function matchNodes(nodes: Map<string, SourceNode>, query: string) {
  const words = query.toLowerCase().trim().split(/\s+/).filter(Boolean)
  return [...nodes.values()].filter(node => {
    const haystack = [node.title, node.detail, node.kind].join(' ').toLowerCase()
    return words.every(word => haystack.includes(word))
  })
}

export function briefText(sources: SourceNode[], note: string) {
  const lines = sources.map((source, i) => {
    const day = source.item?.timestamp ? new Date(source.item.timestamp) : null
    const date = day && Number.isFinite(day.getTime()) ? ' · ' + day.toISOString().slice(0, 10) : ''
    const provenance = referenceTitle(source.chat.title) || 'Untitled chat'
    const title = source.title.slice(0, 120)
    return i + 1 + '. ' + title + date + '\n   ' + source.detail + '\n   From ' + provenance
  })
  return [note.trim(), '## Library references', ...lines].filter(Boolean).join('\n\n')
}
