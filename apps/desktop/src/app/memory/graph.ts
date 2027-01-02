import type { Link, MemoryEntry } from './data'

export interface Point {
  x: number
  y: number
  z: number
}

export interface Camera {
  yaw: number
  pitch: number
  zoom: number
}

interface Edge extends Link {
  topic?: string
}

export interface MemoryGraph {
  nodes: (Point & { entry: MemoryEntry })[]
  edges: Edge[]
}

// Explicit links retain direction. An inferred connection always names its
// evidence, with one sparse star per topic instead of a quadratic clique.
function connections(entries: MemoryEntry[], links: Link[]) {
  const ids = new Set(entries.map(item => item.id))
  const topics = new Map<string, Set<string>>()
  const edges: Edge[] = []
  const pairs = new Set<string>()

  function add(edge: Edge) {
    const { from, to } = edge
    if (!ids.has(from) || !ids.has(to) || from === to) {
      return
    }
    const key = JSON.stringify([from, to])
    if (pairs.has(key) || (edge.topic && pairs.has(JSON.stringify([to, from])))) {
      return
    }
    pairs.add(key)
    edges.push(edge)
  }

  links.forEach(add)
  for (const item of entries) {
    for (const label of item.topics) {
      const topic = label.trim().normalize().toLowerCase()
      if (!topic) {
        continue
      }
      const members = topics.get(topic) ?? new Set<string>()
      members.add(item.id)
      topics.set(topic, members)
    }
  }

  // More specific associations take precedence over broad ones.
  for (const [topic, members] of [...topics].sort((a, b) => a[1].size - b[1].size)) {
    const [from, ...others] = members
    for (const to of others) {
      if (edges.length >= entries.length * 3) {
        return edges
      }
      add({ from, to, topic })
    }
  }

  return edges
}

// Start with a Fibonacci sphere. Relax the springs once per result set, never
// on the animation clock. Equal inputs yield a stable, fully 3D layout.
export function buildGraph(entries: MemoryEntry[], links: Link[]): MemoryGraph {
  const edges = connections(entries, links)
  const nodes = entries.map((entry, index) => {
    const y = 1 - (2 * index + 1) / entries.length
    const angle = index * Math.PI * (3 - Math.sqrt(5))
    const r = entries.length === 1 ? 0 : Math.sqrt(1 - y * y)
    return { entry, x: r * Math.cos(angle), y, z: r * Math.sin(angle) }
  })
  const index = new Map(nodes.map((node, i) => [node.entry.id, i]))
  const springs = edges.map(edge => [index.get(edge.from)!, index.get(edge.to)!])
  const spacing = 1.15 / Math.cbrt(nodes.length + 1)
  const axes = ['x', 'y', 'z'] as const

  for (let tick = 0; tick < 54; tick++) {
    const force = nodes.map(p => ({ x: -p.x * 0.04, y: -p.y * 0.04, z: -p.z * 0.04 }))
    function apply(i: number, j: number, amount: number) {
      for (const axis of axes) {
        const delta = amount * (nodes[i][axis] - nodes[j][axis])
        force[i][axis] += delta
        force[j][axis] -= delta
      }
    }

    for (const [i, a] of nodes.entries()) {
      for (let j = 0; j < i; j++) {
        const b = nodes[j]
        const d2 = (a.x - b.x) ** 2 + (a.y - b.y) ** 2 + (a.z - b.z) ** 2 + 0.002
        apply(i, j, Math.min(0.25, 0.065 / (nodes.length * d2 * Math.sqrt(d2))))
      }
    }

    for (const [i, j] of springs) {
      const a = nodes[i]
      const b = nodes[j]
      const distance = Math.hypot(a.x - b.x, a.y - b.y, a.z - b.z)
      if (distance > spacing) {
        apply(i, j, -0.13 * (1 - spacing / distance))
      }
    }
    for (const [i, p] of nodes.entries()) {
      for (const axis of axes) {
        p[axis] += Math.max(-0.09, Math.min(0.09, force[i][axis])) * (1 - tick / 54)
      }
    }
  }

  const radius = Math.max(0.01, ...nodes.map(p => Math.hypot(p.x, p.y, p.z)))
  for (const point of nodes) {
    for (const axis of axes) {
      point[axis] /= radius
    }
  }

  return { nodes, edges }
}

export function project(point: Point, camera: Camera, width: number, height: number) {
  const { yaw, pitch, zoom } = camera
  const x = Math.cos(yaw) * point.x - Math.sin(yaw) * point.z
  const depth = Math.sin(yaw) * point.x + Math.cos(yaw) * point.z
  const y = Math.cos(pitch) * point.y - Math.sin(pitch) * depth
  const z = Math.sin(pitch) * point.y + Math.cos(pitch) * depth
  const scale = 3.1 / (3.1 - z)
  const unit = Math.min(width, height) * 0.39 * zoom * scale
  return { x: width / 2 + x * unit, y: height / 2 + y * unit, z, scale }
}
