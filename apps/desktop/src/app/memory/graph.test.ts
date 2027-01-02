import { expect, it } from 'vitest'

import type { MemoryEntry } from './data'
import { buildGraph, project } from './graph'

function record(id: string, topics: string[]): MemoryEntry {
  return { id, title: id, topics, excerpt: '', at: 1, truncated: false, source: 'echo' }
}

it('keeps the direction of backlinks, labels shared topics and drops hidden endpoints', () => {
  const notes = [record('a', ['Café']), record('b', ['Café']), record('c', ['CAFE\u0301'])]
  const graph = buildGraph(notes, [
    { from: 'b', to: 'a' },
    { from: 'c', to: 'hidden' }
  ])
  expect(graph.edges).toEqual([
    { from: 'b', to: 'a' },
    { from: 'a', to: 'c', topic: 'café' }
  ])
})

it('projects real depth and stays finite for a single result and a dense topic', () => {
  const camera = { yaw: 0, pitch: 0, zoom: 1 }
  const single = buildGraph([record('a', [])], [])
  expect(project(single.nodes[0], camera, 800, 600)).toMatchObject({ x: 400, y: 300 })
  const graph = buildGraph(
    Array.from({ length: 96 }, (_, i) => record(String(i), ['launch'])),
    []
  )
  expect(graph.edges.length).toBe(95)
  for (const node of graph.nodes) {
    const view = project(node, camera, 800, 600)
    const turned = project(node, { ...camera, yaw: Math.PI / 2 }, 800, 600)
    expect(Number.isFinite(view.x + view.y + view.z)).toBe(true)
    expect(turned.z).toBeCloseTo(node.x)
  }
  expect(new Set(graph.nodes.map(n => n.z)).size).toBeGreaterThan(10)
})
