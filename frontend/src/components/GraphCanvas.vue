<template>
  <div class="graph-wrapper">
    <div class="graph-toolbar">
      <input
        class="input search-input"
        v-model="searchText"
        placeholder="搜索实体名称..."
        @keydown.enter="searchAndFocus"
      />
      <button class="btn btn-primary btn-sm" @click="searchAndFocus" :disabled="!searchText.trim()">定位</button>
      <button class="btn btn-sm" @click="resetView" style="margin-left: 4px;">重置视图</button>
    </div>
    <div class="graph-container" ref="container"></div>
    <div v-if="searchError" class="search-error">{{ searchError }}</div>
  </div>
</template>

<script setup>
import { ref, onMounted, watch, nextTick } from 'vue'
import { Network } from 'vis-network'
import { DataSet } from 'vis-data'

const props = defineProps({
  nodes: { type: Array, default: () => [] },
  edges: { type: Array, default: () => [] },
  highlightedPath: { type: Array, default: () => [] },
  communityColors: { type: Object, default: () => ({}) },
  centralityScores: { type: Object, default: () => ({}) },
  cycleEdges: { type: Array, default: () => [] },
})

const emit = defineEmits(['node-click', 'node-expand'])

const container = ref(null)
const searchText = ref('')
const searchError = ref('')
let network = null
let nodesDataset = new DataSet()
let edgesDataset = new DataSet()

const TYPE_COLORS = {
  Person: { background: '#dbeafe', border: '#3b82f6' },
  Project: { background: '#dcfce7', border: '#22c55e' },
  Product: { background: '#fef3c7', border: '#f59e0b' },
  Department: { background: '#f3e8ff', border: '#8b5cf6' },
  Component: { background: '#ffedd5', border: '#f97316' },
  Entity: { background: '#f1f5f9', border: '#64748b' },
}

const options = {
  nodes: {
    shape: 'dot',
    size: 20,
    font: { size: 13, face: 'system-ui' },
    borderWidth: 2,
  },
  edges: {
    arrows: { to: { enabled: true, scaleFactor: 0.6 } },
    font: { size: 11, align: 'middle', face: 'system-ui' },
    color: { color: '#94a3b8', highlight: '#4f46e5' },
    smooth: { type: 'curvedCW', roundness: 0.15 },
    width: 1,
  },
  physics: {
    solver: 'forceAtlas2Based',
    forceAtlas2Based: { gravitationalConstant: -50, centralGravity: 0.005, springLength: 150 },
    stabilization: { iterations: 150 },
  },
  interaction: {
    hover: true,
    tooltipDelay: 200,
    multiselect: true,
  },
}

function getNodeColor(entityType) {
  return TYPE_COLORS[entityType] || TYPE_COLORS.Entity
}

function buildNodes(nodes) {
  return nodes.map(n => ({
    id: n.id,
    label: n.label || n.name,
    color: getNodeColor(n.entity_type),
    title: `${n.label || n.name} (${n.entity_type})`,
    entityType: n.entity_type,
    size: 20,
  }))
}

function buildEdges(edges) {
  return edges.map(e => ({
    id: e.id,
    from: e.from,
    to: e.to,
    label: e.label,
    title: e.label,
    color: { color: '#94a3b8' },
    width: 1,
  }))
}

function searchAndFocus() {
  searchError.value = ''
  if (!searchText.value.trim() || !network) return

  const query = searchText.value.trim().toLowerCase()
  let found = null

  nodesDataset.forEach(node => {
    if (node.label && node.label.toLowerCase().includes(query)) {
      found = node.id
    }
  })

  if (found !== null) {
    network.focus(found, { scale: 1.5, animation: { duration: 500, easingFunction: 'easeInOutQuad' } })
    network.selectNodes([found])
    emit('node-click', found)
  } else {
    searchError.value = `未找到包含"${searchText.value}"的实体`
  }
}

function resetView() {
  if (!network) return
  network.fit({ animation: { duration: 500 } })
  // Clear all highlights
  nodesDataset.forEach(node => {
    nodesDataset.update({ id: node.id, color: getNodeColor(node.entityType), size: 20, borderWidth: 2 })
  })
  edgesDataset.forEach(edge => {
    edgesDataset.update({ id: edge.id, color: { color: '#94a3b8' }, width: 1 })
  })
}

function initNetwork() {
  if (!container.value) return
  nodesDataset = new DataSet(buildNodes(props.nodes))
  edgesDataset = new DataSet(buildEdges(props.edges))

  network = new Network(container.value, { nodes: nodesDataset, edges: edgesDataset }, options)

  network.on('click', (params) => {
    if (params.nodes.length > 0) {
      emit('node-click', params.nodes[0])
    }
  })

  network.on('doubleClick', (params) => {
    if (params.nodes.length > 0) {
      emit('node-expand', params.nodes[0])
    }
  })
}

watch(() => props.nodes, (newNodes) => {
  const built = buildNodes(newNodes)
  const existingIds = new Set(nodesDataset.getIds())
  const newItems = built.filter(n => !existingIds.has(n.id))
  const removedIds = [...existingIds].filter(id => !newNodes.find(n => n.id === id))
  if (newItems.length > 0) nodesDataset.add(newItems)
  if (removedIds.length > 0) nodesDataset.remove(removedIds)
}, { deep: true })

watch(() => props.edges, (newEdges) => {
  const built = buildEdges(newEdges)
  const existingIds = new Set(edgesDataset.getIds())
  const newItems = built.filter(e => !existingIds.has(e.id))
  const removedIds = [...existingIds].filter(id => !newEdges.find(e => e.id === id))
  if (newItems.length > 0) edgesDataset.add(newItems)
  if (removedIds.length > 0) edgesDataset.remove(removedIds)
}, { deep: true })

// Full path chain highlighting: highlight all nodes AND all edges along the path
watch(() => props.highlightedPath, (pathData) => {
  if (!network) return

  // pathData can be:
  // 1. Array of node IDs (simple highlight)
  // 2. Array of edge objects with from/to/edge_id (full chain)
  if (!pathData || pathData.length === 0) {
    resetView()
    return
  }

  // Determine if it's edge-based chain or node-id-based
  const isEdgeChain = pathData.length > 0 && typeof pathData[0] === 'object' && pathData[0].edge_id !== undefined

  if (isEdgeChain) {
    // Full chain highlighting: highlight every edge and node in the path
    const pathNodeIds = new Set()
    const pathEdgeIds = new Set()
    for (const step of pathData) {
      if (step.from_id !== undefined) pathNodeIds.add(step.from_id)
      if (step.to_id !== undefined) pathNodeIds.add(step.to_id)
      if (step.traversal_from !== undefined) pathNodeIds.add(step.traversal_from)
      if (step.traversal_to !== undefined) pathNodeIds.add(step.traversal_to)
      if (step.edge_id !== undefined) pathEdgeIds.add(step.edge_id)
    }

    nodesDataset.forEach(node => {
      if (pathNodeIds.has(node.id)) {
        nodesDataset.update({ id: node.id, color: { background: '#fef08a', border: '#eab308' }, size: 28, borderWidth: 3 })
      } else {
        nodesDataset.update({ id: node.id, color: getNodeColor(node.entityType), size: 20, borderWidth: 2 })
      }
    })

    edgesDataset.forEach(edge => {
      if (pathEdgeIds.has(edge.id)) {
        edgesDataset.update({ id: edge.id, color: { color: '#4f46e5', highlight: '#4f46e5' }, width: 4 })
      } else {
        edgesDataset.update({ id: edge.id, color: { color: '#94a3b8' }, width: 1 })
      }
    })
  } else {
    // Node-ID based: highlight nodes and any edges between consecutive nodes
    const pathSet = new Set(pathData)

    nodesDataset.forEach(node => {
      if (pathSet.has(node.id)) {
        nodesDataset.update({ id: node.id, color: { background: '#fef08a', border: '#eab308' }, size: 28, borderWidth: 3 })
      } else {
        nodesDataset.update({ id: node.id, color: getNodeColor(node.entityType), size: 20, borderWidth: 2 })
      }
    })

    edgesDataset.forEach(edge => {
      if (pathSet.has(edge.from) && pathSet.has(edge.to)) {
        edgesDataset.update({ id: edge.id, color: { color: '#4f46e5', highlight: '#4f46e5' }, width: 4 })
      } else {
        edgesDataset.update({ id: edge.id, color: { color: '#94a3b8' }, width: 1 })
      }
    })
  }
})

// Cycle edge highlighting (red dashed)
watch(() => props.cycleEdges, (edges) => {
  if (!network || !edges || edges.length === 0) return
  const cycleEdgeIds = new Set(edges.map(e => e.edge_id).filter(Boolean))
  const cycleNodeIds = new Set()
  for (const e of edges) {
    if (e.from_id) cycleNodeIds.add(e.from_id)
    if (e.to_id) cycleNodeIds.add(e.to_id)
  }

  edgesDataset.forEach(edge => {
    if (cycleEdgeIds.has(edge.id)) {
      edgesDataset.update({ id: edge.id, color: { color: '#ef4444' }, width: 3, dashes: [8, 4] })
    }
  })
  nodesDataset.forEach(node => {
    if (cycleNodeIds.has(node.id)) {
      nodesDataset.update({ id: node.id, color: { background: '#fee2e2', border: '#ef4444' }, borderWidth: 3 })
    }
  })
}, { deep: true })

watch(() => props.communityColors, (colors) => {
  if (!network || Object.keys(colors).length === 0) return
  const palette = ['#ef4444', '#f97316', '#eab308', '#22c55e', '#06b6d4', '#3b82f6', '#8b5cf6', '#ec4899']
  nodesDataset.forEach(node => {
    const communityId = colors[node.id]
    if (communityId !== undefined) {
      const colorIdx = communityId % palette.length
      nodesDataset.update({ id: node.id, color: { background: palette[colorIdx] + '33', border: palette[colorIdx] } })
    }
  })
}, { deep: true })

watch(() => props.centralityScores, (scores) => {
  if (!network || Object.keys(scores).length === 0) return
  const maxScore = Math.max(...Object.values(scores), 0.001)
  nodesDataset.forEach(node => {
    const score = scores[node.id] || 0
    const size = 15 + (score / maxScore) * 35
    nodesDataset.update({ id: node.id, size })
  })
}, { deep: true })

onMounted(() => {
  nextTick(() => initNetwork())
})

defineExpose({ searchAndFocus, resetView, focusNode: (id) => {
  if (network) {
    network.focus(id, { scale: 1.5, animation: { duration: 500, easingFunction: 'easeInOutQuad' } })
    network.selectNodes([id])
  }
}})
</script>

<style scoped>
.graph-wrapper {
  width: 100%;
  height: 100%;
  position: relative;
  display: flex;
  flex-direction: column;
}
.graph-toolbar {
  position: absolute;
  top: 12px;
  left: 12px;
  z-index: 10;
  display: flex;
  align-items: center;
  gap: 6px;
  background: rgba(255,255,255,0.95);
  padding: 6px 10px;
  border-radius: 8px;
  box-shadow: 0 2px 8px rgba(0,0,0,0.1);
}
.search-input {
  width: 180px;
}
.graph-container {
  flex: 1;
  width: 100%;
}
.search-error {
  position: absolute;
  top: 52px;
  left: 12px;
  z-index: 10;
  background: #fef2f2;
  color: #dc2626;
  padding: 4px 10px;
  border-radius: 4px;
  font-size: 12px;
}
</style>
