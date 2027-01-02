import './library-map.css'

import { useStore } from '@nanostores/react'
import { type ComponentProps, useDeferredValue, useMemo, useState } from 'react'
import { useNavigate } from 'react-router'

import { Button } from '@/components/ui/button'
import { Codicon } from '@/components/ui/codicon'
import { SearchField } from '@/components/ui/search-field'
import { $activeConnectionId } from '@/store/connections'

import type { IndexedChat } from '../artifacts/item-index-snapshot'

import { openFileItem, openItemChat } from './library-actions'
import { LibraryBrief } from './library-brief'
import {
  BRIEF_LIMIT,
  buildSourceMap,
  type LibraryScope,
  libraryScopes,
  matchNodes,
  PAGE_SIZE,
  type SourceNode
} from './source-map'
import type { ItemIndexView } from './use-item-index'

const icons = { chat: 'comment-discussion', file: 'file', link: 'link', image: 'file-media' }
const labels = { chat: 'Chat', file: 'File', link: 'Link', image: 'Image' }

function NodeMark({ node }: { node: SourceNode }) {
  return (
    <span className="libmap-mark" data-kind={node.kind}>
      <Codicon aria-hidden name={icons[node.kind]} />
    </span>
  )
}

interface MapProps extends ComponentProps<'section'> {
  index: ItemIndexView
  onBack: () => void
}

export function LibraryMap({ index, onBack, ...props }: MapProps) {
  const groups = useMemo(() => libraryScopes(index.chats), [index.chats])
  const active = useStore($activeConnectionId)
  const [selected, setSelected] = useState('')
  const scope = groups.find(group => group.key === selected) ?? groups[0]
  return (
    <section {...props} aria-label="Source map" className="libmap" data-page-surface="">
      <header className="libmap-header">
        <Button onClick={onBack} size="sm" variant="secondary">
          <Codicon aria-hidden name="arrow-left" />
          Library
        </Button>
        <h1>Library map</h1>
        {groups.length > 1 ? (
          <select
            aria-label="Agent and connection"
            onChange={event => setSelected(event.target.value)}
            value={scope?.key}
          >
            {groups.map(group => (
              <option key={group.key} value={group.key}>
                {group.profile} · {group.connectionId}
              </option>
            ))}
          </select>
        ) : (
          scope && <span>{scope.profile}</span>
        )}
        <Button
          aria-label="Refresh map"
          disabled={index.refreshing}
          onClick={() => void index.refresh()}
          size="icon"
          variant="secondary"
        >
          <Codicon aria-hidden name="refresh" spinning={index.refreshing} />
        </Button>
      </header>
      {Boolean(index.error) && <p role="alert">Some chats could not be refreshed. Try refreshing the map.</p>}
      {scope ? (
        <MapWorkspace key={JSON.stringify([active, scope.key])} scope={scope} />
      ) : (
        <p role="status">
          {index.refreshing
            ? 'Looking for sources…'
            : 'Files, images and links from recent chats will appear here. Ask Eva to create a document or share a link.'}
        </p>
      )}
    </section>
  )
}

interface ViewState {
  key: string
  page: number
}

interface SourceDetailsProps {
  center: (node: SourceNode) => void
  count: number
  focus: SourceNode
  inBrief: boolean
  linked: SourceNode[]
  needle: string
  rail: SourceNode[]
  toggle: (node: SourceNode) => void
  visit: (chat: IndexedChat) => void
}

function SourceDetails({ center, count, focus, inBrief, linked, needle, rail, toggle, visit }: SourceDetailsProps) {
  return (
    <aside aria-label="Source details" className="libmap-inspector">
      <div className="libmap-selected">
        <NodeMark node={focus} />
        <div>
          <small>{labels[focus.kind]}</small>
          <h2>{focus.title}</h2>
        </div>
      </div>
      <p>{focus.item ? focus.detail : 'Follow a source to find the other chats that used it.'}</p>
      <div className="libmap-choices">
        {focus.item ? (
          <>
            <Button disabled={count >= BRIEF_LIMIT && !inBrief} onClick={() => toggle(focus)} size="sm">
              {inBrief ? 'Remove from brief' : count >= BRIEF_LIMIT ? 'Brief full' : 'Add to brief'}
            </Button>
            <Button onClick={() => void openFileItem(focus.item!, focus.chat)} size="sm" variant="secondary">
              Open source
            </Button>
          </>
        ) : (
          <Button onClick={() => visit(focus.chat)} size="sm" variant="secondary">
            Open chat
          </Button>
        )}
      </div>
      <MapDirectory
        entries={needle || !focus.item ? rail : linked}
        key={needle || focus.key}
        onFocus={center}
        onVisit={visit}
        title={needle ? 'Search results' : focus.item ? 'Referenced in' : 'Browse chats'}
      />
    </aside>
  )
}

function MapWorkspace({ scope }: { scope: LibraryScope }) {
  const nodes = useMemo(() => buildSourceMap(scope), [scope])
  const [trail, setTrail] = useState<ViewState[]>([])
  const [query, setQuery] = useState('')
  const [selected, setSelected] = useState<string[]>([])
  const [review, setReview] = useState(false)
  const [note, setNote] = useState('')
  const [title, setTitle] = useState('')
  const navigate = useNavigate()
  const needle = useDeferredValue(query.trim())
  const hits = useMemo(() => (needle ? matchNodes(nodes, needle) : []), [nodes, needle])
  const current = trail.at(-1)
  const focus = nodes.get(current?.key ?? '') ?? nodes.values().next().value
  if (!focus) {
    return null
  }
  const linked = focus.peers.flatMap(id => nodes.get(id) ?? [])
  const rail = needle ? hits : scope.chats.flatMap(chat => nodes.get('chat:' + chat.key) ?? [])
  const sources = selected.flatMap(key => nodes.get(key) ?? [])
  const pages = Math.max(1, Math.ceil(linked.length / PAGE_SIZE))
  const page = Math.min(current?.page ?? 0, pages - 1)
  const shown = linked.slice(page * PAGE_SIZE, (page + 1) * PAGE_SIZE)
  function center(node: SourceNode) {
    setTrail(previous => [...previous.slice(-39), { key: node.key, page: 0 }])
    setReview(false)
    setQuery('')
  }
  function turn(next: number) {
    setTrail(previous => [...previous.slice(0, -1), { key: focus!.key, page: next }])
  }
  function toggle(node: SourceNode) {
    if (selected.includes(node.key)) {
      setSelected(sources.filter(s => s.key !== node.key).map(s => s.key))
    } else if (node.item && sources.length < BRIEF_LIMIT) {
      setSelected([...sources.map(s => s.key), node.key])
      if (!title) {
        setTitle(nodes.get('chat:' + node.chat.key)?.title || node.title)
      }
    }
  }
  function visit(chat: IndexedChat) {
    const item = chat.items[0]
    if (item) {
      openItemChat(item, chat, navigate)
    }
  }
  return (
    <>
      <div className="libmap-tools">
        <SearchField
          aria-label="Find a chat or source"
          escapeClears
          onChange={value => {
            setReview(false)
            setQuery(value)
          }}
          placeholder="Find a chat or source"
          value={query}
          variant="box"
        />
        <span>
          {scope.chats.length} chats · {nodes.size - scope.chats.length} sources
        </span>
        <Button
          disabled={!sources.length && !note}
          onClick={() => setReview(!review)}
          size="sm"
          variant={review ? 'secondary' : 'default'}
        >
          Review brief ({sources.length})
        </Button>
      </div>
      <div className={review ? 'libmap-body is-reviewing' : 'libmap-body'}>
        <div className="libmap-canvas">
          <div className="libmap-line">
            <Button disabled={!trail.length} onClick={() => setTrail(t => t.slice(0, -1))} size="sm" variant="ghost">
              <Codicon aria-hidden name="arrow-left" />
              Previous
            </Button>
            <span>
              {focus.item ? 'Referenced in' : 'Created or shared here'} · {linked.length}
            </span>
          </div>
          <MapDrawing center={focus} onFocus={center} peers={shown} selected={selected} />
          <div className="libmap-foot">
            {Object.entries(labels).map(([kind, label]) => (
              <span data-kind={kind} key={kind}>
                {label}
              </span>
            ))}
            {pages > 1 && (
              <div>
                <Button
                  aria-label="Previous group"
                  disabled={page === 0}
                  onClick={() => turn(page - 1)}
                  size="icon"
                  variant="ghost"
                >
                  <Codicon name="chevron-left" />
                </Button>
                {page + 1} / {pages}
                <Button
                  aria-label="Next group"
                  disabled={page === pages - 1}
                  onClick={() => turn(page + 1)}
                  size="icon"
                  variant="ghost"
                >
                  <Codicon name="chevron-right" />
                </Button>
              </div>
            )}
          </div>
        </div>
        {review ? (
          <LibraryBrief
            note={note}
            onClose={() => setReview(false)}
            onNote={setNote}
            onRemove={key => setSelected(items => items.filter(item => item !== key))}
            onTitle={setTitle}
            scope={scope}
            sources={sources}
            title={title}
          />
        ) : (
          <SourceDetails
            center={center}
            count={sources.length}
            focus={focus}
            inBrief={selected.includes(focus.key)}
            linked={linked}
            needle={needle}
            rail={rail}
            toggle={toggle}
            visit={visit}
          />
        )}
      </div>
    </>
  )
}

interface DirectoryProps {
  entries: SourceNode[]
  onFocus: (node: SourceNode) => void
  onVisit: (chat: IndexedChat) => void
  title: string
}

function MapDirectory({ entries, onFocus, onVisit, title }: DirectoryProps) {
  const [count, setCount] = useState(24)
  return (
    <div className="libmap-directory">
      <strong>
        {title} · {entries.length}
      </strong>
      {!entries.length && <p>No matches. Try a filename or chat title.</p>}
      {entries.slice(0, count).map(node => (
        <div key={node.key}>
          <button
            aria-label={'Focus ' + node.title}
            className="libmap-target"
            onClick={() => onFocus(node)}
            type="button"
          >
            <NodeMark node={node} />
            <span>
              {node.title}
              <small>{node.item ? node.detail : node.peers.length + ' sources'}</small>
            </span>
          </button>
          {!node.item && (
            <Button
              aria-label={'Open chat ' + node.title}
              onClick={() => onVisit(node.chat)}
              size="icon"
              variant="ghost"
            >
              <Codicon aria-hidden name="link-external" />
            </Button>
          )}
        </div>
      ))}
      {entries.length > count && (
        <Button onClick={() => setCount(n => n + 24)} size="sm" variant="ghost">
          Show more
        </Button>
      )}
    </div>
  )
}

interface DrawingProps {
  center: SourceNode
  onFocus: (node: SourceNode) => void
  peers: SourceNode[]
  selected: string[]
}

function MapDrawing({ center, onFocus, peers, selected }: DrawingProps) {
  const points = peers.map((node, i) => {
    const angle = (i * 2 * Math.PI) / peers.length + (peers.length % 2 ? -Math.PI / 2 : 0)
    return { node, x: 50 + Math.cos(angle) * 34, y: 50 + Math.sin(angle) * 34 }
  })
  return (
    <div className="libmap-diagram" key={center.key}>
      <svg aria-hidden preserveAspectRatio="none" viewBox="0 0 100 100">
        {points.map(({ node, x, y }) => (
          <line data-kind={node.kind} key={node.key} vectorEffect="non-scaling-stroke" x1={50} x2={x} y1={50} y2={y} />
        ))}
      </svg>
      <div className="libmap-hub">
        <NodeMark node={center} />
        <strong title={center.title}>{center.title}</strong>
      </div>
      {points.map(({ node, x, y }) => (
        <button
          aria-label={'Explore ' + node.title}
          className="libmap-leaf"
          key={node.key}
          onClick={() => onFocus(node)}
          style={{ left: x + '%', top: y + '%' }}
          title={node.title}
          type="button"
        >
          <NodeMark node={node} />
          <span>{node.title}</span>
          {selected.includes(node.key) && <small>In brief</small>}
        </button>
      ))}
    </div>
  )
}
