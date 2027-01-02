import './memory.css'

import { useStore } from '@nanostores/react'
import { useEffect, useMemo, useState } from 'react'

import { PageLoader } from '@/components/page-loader'
import { Button } from '@/components/ui/button'
import { Codicon } from '@/components/ui/codicon'
import { EmptyState } from '@/components/ui/empty-state'
import { ErrorState } from '@/components/ui/error-state'
import { SearchField } from '@/components/ui/search-field'
import { useI18n } from '@/i18n'
import { $focusedAgentOwner, type FocusedAgentOwner } from '@/store/focused-agent'
import { $memoryStatusRevision } from '@/store/memory-status'
import { usePortalShell } from '@/store/shell-variant'

import { PageHeader } from '../redesign/page-header'

import {
  dateLabel,
  type MemoryEntry,
  type MemoryResult,
  type MemorySnapshot,
  readMemory,
  type Source,
  sourceLabel
} from './data'
import { buildGraph, type MemoryGraph } from './graph'
import { MemoryMap } from './map'

interface BrowseProps {
  owner: FocusedAgentOwner
}

function useSnapshot(owner: FocusedAgentOwner, query: string, at: number | null, refresh: number) {
  const [state, setState] = useState<{ data?: MemoryResult; error?: boolean; pending: boolean }>({ pending: true })
  const { profile, connectionId } = owner
  useEffect(() => {
    let cancelled = false
    setState(previous => ({ data: previous.data, pending: true }))
    const timer = window.setTimeout(
      () => {
        void readMemory({ profile, connectionId }, query, at).then(
          data => {
            if (!cancelled) {
              setState({ data, pending: false })
            }
          },
          () => {
            if (!cancelled) {
              setState({ error: true, pending: false })
            }
          }
        )
      },
      query || at !== null ? 190 : 0
    )
    return () => {
      cancelled = true
      window.clearTimeout(timer)
    }
  }, [profile, connectionId, query, at, refresh])
  return state
}

interface RecordProps {
  item: MemoryEntry
  graph: MemoryGraph
  select: (id: string) => void
}

function Inspector({ item, graph, select }: RecordProps) {
  const records = new Map(graph.nodes.map(node => [node.entry.id, node.entry]))
  const connections = graph.edges.filter(edge => edge.from === item.id || edge.to === item.id)

  return (
    <aside aria-label="Memory details" className="memory-detail">
      <div className="memory-meta">
        <span data-source={item.source}>{sourceLabel[item.source]}</span>
        <span>
          {item.filename ? 'Indexed ' : ''}
          {dateLabel(item.at)}
        </span>
      </div>
      <h2>{item.title}</h2>
      {item.slot && (
        <p className="memory-meta">
          {item.slot} · v{item.version}
          {item.origin && item.origin !== 'unknown' ? ' · ' + item.origin : ''}
        </p>
      )}
      {item.filename && <p className="memory-meta">{item.filename}</p>}
      <p className="memory-body">
        {item.excerpt}
        {item.truncated && '…'}
      </p>
      {item.topics.length > 0 && (
        <p className="memory-topics">
          {[...new Set(item.topics.map(topic => topic.toLowerCase()))].slice(0, 6).join(' · ')}
        </p>
      )}
      {connections.length > 0 && (
        <div className="memory-neighbors">
          <h3>Connections · {connections.length}</h3>
          {connections.map(edge => {
            const forward = edge.from === item.id
            const related = records.get(forward ? edge.to : edge.from)!
            return (
              <button key={JSON.stringify([edge.from, edge.to])} onClick={() => select(related.id)}>
                <span className="memory-meta">
                  {edge.topic ? 'Shared · ' + edge.topic : forward ? 'Links to' : 'Backlink'}
                </span>
                <span>{related.title}</span>
              </button>
            )
          })}
        </div>
      )}
    </aside>
  )
}

type SourceFilter = Source | 'all'

interface SourceFiltersProps {
  at: number | null
  count: number
  pending: boolean
  setSource: (value: SourceFilter) => void
  snapshot: MemorySnapshot
  source: SourceFilter
}

function SourceFilters({ at, count, pending, setSource, snapshot, source }: SourceFiltersProps) {
  const { t } = useI18n()
  return (
    <>
      {' '}
      <div className="memory-filters">
        {at === null && snapshot.atlas ? (
          <div aria-label="Source" className="memory-switch" role="group">
            {(['all', 'echo', 'atlas'] as const).map(value => (
              <Button
                aria-pressed={source === value}
                key={value}
                onClick={() => setSource(value)}
                size="sm"
                variant={source === value ? 'secondary' : 'ghost'}
              >
                {value === 'all' ? (
                  t.starmap.filterAll
                ) : (
                  <>
                    <span className="memory-dot" data-source={value} />
                    {sourceLabel[value]}
                  </>
                )}
              </Button>
            ))}
          </div>
        ) : (
          <span>{at === null ? 'Eva Echo' : 'Echo facts · ' + dateLabel(at, true)}</span>
        )}
        <span role="status">{pending ? 'Searching…' : count + (count === 1 ? ' record' : ' records')}</span>
      </div>
      {snapshot.issues.length > 0 && (
        <p className="memory-warning" role="alert">
          Couldn’t read {snapshot.issues.map(key => sourceLabel[key]).join(' or ')}. Refresh to retry.
        </p>
      )}
      {snapshot.limited.length > 0 && (
        <p className="memory-meta">Showing up to 48 records per source. Narrow your search to see more.</p>
      )}
    </>
  )
}

interface HistoryProps {
  at: number | null
  moments: number[]
  setAt: (value: number | null) => void
}

function History({ at, moments, setAt }: HistoryProps) {
  if (!moments.length && at === null) {
    return null
  }
  const position =
    at === null
      ? moments.length
      : Math.max(
          0,
          moments.findLastIndex(moment => moment <= at)
        )
  return (
    <div className="memory-time">
      <label>
        <span>Echo history</span>
        <input
          aria-valuetext={at === null ? 'Current' : dateLabel(at, true)}
          max={moments.length}
          min={0}
          onChange={event => {
            setAt(moments[Number(event.target.value)] ?? null)
          }}
          step={1}
          type="range"
          value={position}
        />
      </label>
      <input
        aria-label="Echo facts at the end of a UTC day"
        max="9999-12-31"
        onChange={event => {
          const day = event.currentTarget.valueAsNumber
          if (!event.currentTarget.validity.valid) {
            return
          }
          setAt(Number.isFinite(day) ? day / 1000 + 86399 : null)
        }}
        title="Look up facts at the end of this UTC day"
        type="date"
        value={at === null ? '' : new Date(at * 1000).toISOString().slice(0, 10)}
      />
      <Button disabled={at === null} onClick={() => setAt(null)} size="sm" variant="outline">
        Latest
      </Button>
    </div>
  )
}

function visibleRecords(snapshot: MemorySnapshot | undefined, source: SourceFilter, at: number | null) {
  return (snapshot?.entries ?? [])
    .filter(item => at !== null || !snapshot?.atlas || source === 'all' || item.source === source)
    .sort((a, b) => b.at - a.at)
}

function Browser({ owner }: BrowseProps) {
  const { t } = useI18n()
  const portal = usePortalShell()
  const [query, setQuery] = useState('')
  const [refresh, refreshNow] = useState(0)
  const [source, setSource] = useState<SourceFilter>('all')
  const [at, setAt] = useState<number | null>(null)
  const [mode, setMode] = useState<'map' | 'timeline'>('map')
  const [selected, select] = useState('')
  const { data, pending, error } = useSnapshot(owner, query.trim(), at, refresh)
  const snapshot = data?.available ? data : undefined
  const entries = useMemo(() => visibleRecords(snapshot, source, at), [snapshot, source, at])
  const graph = useMemo(() => buildGraph(entries, snapshot?.links ?? []), [entries, snapshot])
  const filtered = Boolean(query.trim()) || at !== null || source !== 'all'
  const match = query.trim().normalize().toLowerCase()
  const item =
    entries.find(entry => entry.id === selected) ??
    entries.find(entry => entry.title.normalize().toLowerCase() === match) ??
    entries[0]
  const actions = (
    <Button aria-label={t.starmap.refresh} onClick={() => refreshNow(n => n + 1)} size="icon-sm" variant="ghost">
      <Codicon name="refresh" spinning={pending} />
    </Button>
  )
  const clear = () => {
    setQuery('')
    setAt(null)
    setSource('all')
  }

  return (
    <section aria-label={t.starmap.memory} className="memory-page" data-page-surface="">
      <div className="memory-stage page-stage">
        {portal ? (
          <PageHeader badge={<span className="memory-profile">{owner.profile}</span>} title={t.starmap.memory} />
        ) : (
          <header className="memory-header">
            <h1>{t.starmap.memory}</h1>
            <span className="memory-profile">{owner.profile}</span>
          </header>
        )}
        {error && (
          <ErrorState
            description="Check the connection and that this gateway supports memory browsing."
            title="Couldn’t load memory"
          >
            <Button onClick={() => refreshNow(n => n + 1)}>Retry</Button>
          </ErrorState>
        )}
        {pending && !data && <PageLoader label={t.starmap.loading} />}
        {data && !data.available && (
          <EmptyState
            description="Choose Eva Echo in this agent’s memory settings to browse saved notes and dated facts. Memory Atlas adds indexed files and links."
            title="Memory browsing needs a compatible provider"
          />
        )}
        {snapshot && (
          <>
            <div className="memory-tools">
              <SearchField
                aria-label="Search memory"
                containerClassName="memory-search"
                escapeClears
                loading={pending}
                onChange={value => {
                  select('')
                  setQuery(value.slice(0, 240))
                }}
                onClear={() => setQuery('')}
                placeholder={at !== null ? 'Search facts at this time' : 'Search notes, topics and files'}
                value={query}
                variant="box"
              />
              <div aria-label="View" className="memory-switch" role="group">
                {(['map', 'timeline'] as const).map(value => (
                  <Button
                    aria-pressed={mode === value}
                    key={value}
                    onClick={() => setMode(value)}
                    size="sm"
                    variant={mode === value ? 'secondary' : 'ghost'}
                  >
                    <Codicon name={value === 'map' ? 'globe' : 'history'} />
                    {value === 'map' ? '3D map' : 'Timeline'}
                  </Button>
                ))}
                {actions}
              </div>
            </div>
            <SourceFilters
              at={at}
              count={entries.length}
              pending={pending}
              setSource={setSource}
              snapshot={snapshot}
              source={source}
            />
            <div aria-busy={pending} className="memory-workspace">
              {pending ? (
                <PageLoader label={t.starmap.loading} />
              ) : item ? (
                <>
                  {mode === 'map' ? (
                    <MemoryMap graph={graph} onSelect={select} selected={item.id} />
                  ) : (
                    <div aria-label="Timeline" className="memory-list">
                      {entries.map(record => (
                        <button aria-pressed={item.id === record.id} key={record.id} onClick={() => select(record.id)}>
                          <span className="memory-meta">
                            <span data-source={record.source}>{sourceLabel[record.source]}</span>
                            {dateLabel(record.at, true)}
                          </span>
                          <strong>{record.title}</strong>
                          <span>{record.excerpt}</span>
                        </button>
                      ))}
                    </div>
                  )}
                  <Inspector graph={graph} item={item} key={item.id} select={select} />
                </>
              ) : (
                <EmptyState
                  action={
                    filtered ? (
                      <Button onClick={clear} variant="outline">
                        Clear filters
                      </Button>
                    ) : undefined
                  }
                  description={
                    filtered
                      ? 'Change the search or time to see more.'
                      : 'Ask Eva to remember a decision, then refresh this page.'
                  }
                  title={filtered ? 'No matching memories' : 'No memories yet'}
                />
              )}
            </div>
            <History
              at={at}
              moments={snapshot.moments}
              setAt={value => {
                setAt(value)
                select('')
              }}
            />
          </>
        )}
      </div>
    </section>
  )
}

export function MemoryView() {
  const owner = useStore($focusedAgentOwner)
  const revision = useStore($memoryStatusRevision)
  if (!owner?.connectionId) {
    return (
      <EmptyState
        description="Open a chat with the agent, then return to Memory."
        title="Choose an agent to browse memory"
      />
    )
  }
  // Never retain results, input or an in-flight request across owner changes.
  return <Browser key={JSON.stringify([owner.connectionId, owner.profile, revision])} owner={owner} />
}
