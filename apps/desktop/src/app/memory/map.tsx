import { useEffect, useRef, useState } from 'react'

import { Button } from '@/components/ui/button'
import { Codicon } from '@/components/ui/codicon'

import { type Camera, type MemoryGraph, project } from './graph'

const initial = { yaw: -0.56, pitch: 0.44, zoom: 1 }
const zoomTo = (zoom: number) => Math.max(0.5, Math.min(3, zoom))

interface MapProps {
  graph: MemoryGraph
  selected: string
  onSelect: (id: string) => void
}

interface Gesture {
  camera: Camera
  x: number
  y: number
  id?: string
  pointer: number
  dragged: boolean
}

// Two great circles make the viewing angle legible even for a sparse result.
function orbit(camera: Camera, width: number, height: number, vertical: boolean) {
  return Array.from({ length: 96 }, (_, i) => {
    const theta = (2 * Math.PI * i) / 96
    const v = Math.sin(theta)
    const point = { x: Math.cos(theta), y: vertical ? v : 0, z: vertical ? 0 : v }
    const { x, y } = project(point, camera, width, height)
    return x + ',' + y
  }).join(' ')
}

function projectScene(graph: MemoryGraph, camera: Camera, width: number, height: number, active: string) {
  const points = graph.nodes
    .map(point => ({
      ...project(point, camera, width, height),
      entry: point.entry
    }))
    .sort((a, b) => a.z - b.z)
  const byId = new Map(points.map(p => [p.entry.id, p]))
  const edges = graph.edges
    .map(edge => ({
      ...edge,
      start: byId.get(edge.from)!,
      end: byId.get(edge.to)!,
      highlighted: edge.from === active || edge.to === active
    }))
    .sort((a, b) => Number(a.highlighted) - Number(b.highlighted))
  const related = new Set(edges.filter(e => e.highlighted).flatMap(e => [e.from, e.to]))
  const priority = (id: string) => (id === active ? 2 : Number(related.has(id)))
  const candidates = points
    .slice()
    .reverse()
    .sort((a, b) => priority(b.entry.id) - priority(a.entry.id))
  const labels: { title: string; id: string; x: number; y: number; size: number }[] = []
  for (const p of candidates) {
    const text = p.entry.title.replace(/\s+/g, ' ')
    const title = text.length > 21 ? text.slice(0, 20) + '…' : text
    const size = Math.min(width - 16, title.length * 6.7 + 12)
    const x = Math.max(size / 2 + 6, Math.min(width - size / 2 - 6, p.x))
    const y = p.y < 38 ? p.y + 25 : p.y - 22
    if (p.x < 0 || p.x > width || p.y < 0 || p.y > height) {
      continue
    }
    if (labels.some(l => Math.abs(l.y - y) < 20 && Math.abs(l.x - x) < (size + l.size) / 2)) {
      continue
    }
    if (p.entry.id !== active && points.some(q => Math.abs(y - q.y) < 15 && Math.abs(x - q.x) < size / 2 + 6)) {
      continue
    }
    labels.push({ title, id: p.entry.id, x, y, size })
    if (labels.length >= Math.min(14, Math.ceil(width / 52))) {
      break
    }
  }
  return { points, edges, labels, related }
}

export function MemoryMap({ graph, selected, onSelect }: MapProps) {
  const plane = useRef<SVGSVGElement>(null)
  const gesture = useRef<Gesture | null>(null)
  const [camera, setCamera] = useState(initial)
  const [hover, setHover] = useState<string | null>(null)
  const [{ width, height }, setSize] = useState({ width: 500, height: 400 })
  const active = hover ?? selected
  const { points, edges, labels, related } = projectScene(graph, camera, width, height, active)

  function zoom(factor: number) {
    setCamera(c => ({ ...c, zoom: zoomTo(c.zoom * factor) }))
  }

  useEffect(() => {
    const element = plane.current!
    const observer = new ResizeObserver(([entry]) => {
      const box = entry.contentRect
      if (box.width && box.height) {
        setSize({ width: box.width, height: box.height })
      }
    })
    observer.observe(element)
    const wheel = (event: WheelEvent) => {
      if (event.ctrlKey || event.metaKey) {
        return
      }
      event.preventDefault()
      zoom(Math.exp(-Math.max(-120, Math.min(120, event.deltaY)) * 0.002))
    }
    element.addEventListener('wheel', wheel, { passive: false })
    return () => {
      element.removeEventListener('wheel', wheel)
      observer.disconnect()
    }
  }, [])

  return (
    <div className="memory-map">
      <svg
        aria-label="3D memory map. Use Timeline for a list of all records."
        onLostPointerCapture={() => {
          gesture.current = null
        }}
        onPointerDown={event => {
          if (event.button !== 0 || !event.isPrimary) {
            return
          }
          const id = (event.target as Element).closest('[data-record]')?.getAttribute('data-record') ?? undefined
          gesture.current = { camera, id, x: event.clientX, y: event.clientY, pointer: event.pointerId, dragged: false }
          event.currentTarget.setPointerCapture(event.pointerId)
          setHover(null)
        }}
        onPointerLeave={() => setHover(null)}
        onPointerMove={event => {
          const g = gesture.current
          if (!g || event.pointerId !== g.pointer) {
            return
          }
          const dx = event.clientX - g.x
          const dy = event.clientY - g.y
          if (!g.dragged && Math.hypot(dx, dy) < 4) {
            return
          }
          g.dragged = true
          setCamera({ ...g.camera, yaw: g.camera.yaw + dx * 0.009, pitch: g.camera.pitch + dy * 0.009 })
        }}
        onPointerUp={event => {
          const g = gesture.current
          if (g?.pointer !== event.pointerId) {
            return
          }
          if (!g.dragged && g.id) {
            onSelect(g.id)
          }
          gesture.current = null
        }}
        ref={plane}
        role="img"
        viewBox={`0 0 ${width} ${height}`}
      >
        <polygon className="memory-orbit" points={orbit(camera, width, height, false)} />
        <polygon className="memory-orbit" points={orbit(camera, width, height, true)} />
        {edges.map(edge => (
          <line
            className={edge.highlighted ? 'memory-edge active' : 'memory-edge'}
            key={JSON.stringify([edge.from, edge.to])}
            strokeDasharray={edge.topic ? '3 4' : undefined}
            x1={edge.start.x}
            x2={edge.end.x}
            y1={edge.start.y}
            y2={edge.end.y}
          />
        ))}
        {points.map(({ x, y, z, scale, entry }) => {
          const current = selected === entry.id
          const focus = active === entry.id
          const r = (current || focus ? 8 : 5.75) * scale
          return (
            <g
              data-record={entry.id}
              data-source={entry.source}
              key={entry.id}
              onPointerEnter={() => {
                if (!gesture.current) {
                  setHover(entry.id)
                }
              }}
              onPointerLeave={() => setHover(null)}
              opacity={current || focus || related.has(entry.id) ? 1 : 0.83 + z * 0.16}
              transform={`translate(${x},${y})`}
            >
              <title>{entry.title}</title>
              <circle fill="transparent" r={Math.max(13, r + 7)} />
              <circle
                fill="currentColor"
                opacity={current ? 0.13 : 0.07}
                pointerEvents="none"
                r={r * (current ? 3.5 : 2.2)}
              />
              {current && <circle fill="none" r={r + 5} stroke="currentColor" strokeWidth="1.4" />}
              <circle fill="currentColor" r={r} stroke="var(--ui-bg-primary)" strokeWidth="1.4" />
              <circle cx={-r * 0.24} cy={-r * 0.25} fill="var(--ui-text-primary)" opacity={0.55} r={r * 0.34} />
            </g>
          )
        })}
        {labels.map(label => (
          <text
            className={label.id === active ? 'active' : ''}
            data-record={label.id}
            key={label.id}
            textAnchor="middle"
            x={label.x}
            y={label.y}
          >
            {label.title}
          </text>
        ))}
      </svg>
      <div className="memory-map-controls">
        <Button aria-label="Zoom out" onClick={() => zoom(0.8)} size="icon-sm" variant="ghost">
          <Codicon name="dash" />
        </Button>
        <Button aria-label="Reset view" onClick={() => setCamera(initial)} size="icon-sm" variant="ghost">
          <Codicon name="screen-full" />
        </Button>
        <Button aria-label="Zoom in" onClick={() => zoom(1.25)} size="icon-sm" variant="ghost">
          <Codicon name="add" />
        </Button>
      </div>
      <span className="memory-map-hint">Drag to rotate</span>
    </div>
  )
}
