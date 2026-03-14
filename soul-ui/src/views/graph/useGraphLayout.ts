/**
 * Dagre layout helper for Vue Flow graphs.
 */
import dagre from '@dagrejs/dagre'
import type { Node, Edge } from '@vue-flow/core'

export interface LayoutOptions {
  direction?: 'TB' | 'LR'
  nodeWidth?: number
  nodeHeight?: number
  ranksep?: number
  nodesep?: number
}

export function applyDagreLayout<TNode extends Node, TEdge extends Edge>(
  nodes: TNode[],
  edges: TEdge[],
  options: LayoutOptions = {},
): { nodes: TNode[]; edges: TEdge[] } {
  const {
    direction = 'TB',
    nodeWidth = 180,
    nodeHeight = 60,
    ranksep = 80,
    nodesep = 40,
  } = options

  const g = new dagre.graphlib.Graph()
  g.setDefaultEdgeLabel(() => ({}))
  g.setGraph({ rankdir: direction, ranksep, nodesep })

  for (const node of nodes) {
    g.setNode(node.id, { width: nodeWidth, height: nodeHeight })
  }
  for (const edge of edges) {
    g.setEdge(edge.source, edge.target)
  }

  dagre.layout(g)

  const layoutNodes = nodes.map((node): TNode => {
    const pos = g.node(node.id)
    return {
      ...node,
      position: {
        x: pos.x - nodeWidth / 2,
        y: pos.y - nodeHeight / 2,
      },
    }
  })

  return { nodes: layoutNodes, edges }
}
