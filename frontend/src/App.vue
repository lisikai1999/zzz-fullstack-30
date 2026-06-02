<template>
  <div id="app">
    <header class="header">
      <h1>企业知识图谱问答系统</h1>
      <div style="display: flex; align-items: center; gap: 16px;">
        <span class="stats" v-if="stats">
          {{ stats.entity_count }} 个实体 · {{ stats.relation_count }} 条关系
        </span>
        <div class="tab-bar">
          <button :class="['tab', { active: leftTab === 'ingest' }]" @click="leftTab = 'ingest'">导入</button>
          <button :class="['tab', { active: leftTab === 'manage' }]" @click="leftTab = 'manage'">管理</button>
          <button :class="['tab', { active: leftTab === 'analysis' }]" @click="leftTab = 'analysis'">分析</button>
        </div>
      </div>
    </header>
    <div class="main-layout">
      <aside class="left-panel">
        <IngestionPanel v-if="leftTab === 'ingest'" @ingested="handleChanged" />
        <ManagePanel v-if="leftTab === 'manage'" :entities="allEntities" @changed="handleChanged" />
        <AnalysisPanel
          v-if="leftTab === 'analysis'"
          :entities="allEntities"
          @highlight-path="handleHighlightPath"
          @color-communities="handleColorCommunities"
          @size-centrality="handleSizeCentrality"
          @highlight-cycles="handleHighlightCycles"
        />
      </aside>
      <main class="center-panel">
        <GraphCanvas
          ref="graphCanvas"
          :nodes="graphNodes"
          :edges="graphEdges"
          :highlighted-path="highlightedPath"
          :community-colors="communityColors"
          :centrality-scores="centralityScores"
          :cycle-edges="cycleEdges"
          @node-click="handleNodeClick"
          @node-expand="handleNodeExpand"
        />
      </main>
      <aside class="right-panel">
        <QAPanel @answer-received="handleAnswer" />
        <ReasoningPath
          :paths="reasoningPaths"
          @step-click="handleStepClick"
        />
        <EntityDetail
          :entity="selectedEntity"
          @navigate="handleNavigate"
        />
      </aside>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import api from './api/index.js'
import GraphCanvas from './components/GraphCanvas.vue'
import QAPanel from './components/QAPanel.vue'
import ReasoningPath from './components/ReasoningPath.vue'
import EntityDetail from './components/EntityDetail.vue'
import AnalysisPanel from './components/AnalysisPanel.vue'
import IngestionPanel from './components/IngestionPanel.vue'
import ManagePanel from './components/ManagePanel.vue'

const graphCanvas = ref(null)
const graphNodes = ref([])
const graphEdges = ref([])
const highlightedPath = ref([])
const communityColors = ref({})
const centralityScores = ref({})
const cycleEdges = ref([])
const reasoningPaths = ref([])
const selectedEntity = ref(null)
const allEntities = ref([])
const stats = ref(null)
const leftTab = ref('ingest')

async function loadInitialGraph() {
  try {
    const { data } = await api.getFullGraph(200)
    graphNodes.value = data.nodes
    graphEdges.value = data.edges
  } catch (e) {
    console.error('Failed to load graph:', e)
  }
}

async function loadEntities() {
  try {
    const { data } = await api.getEntities({ limit: 1000 })
    allEntities.value = data
  } catch (e) {
    console.error('Failed to load entities:', e)
  }
}

async function loadStats() {
  try {
    const { data } = await api.getStats()
    stats.value = data
  } catch (e) {
    console.error('Failed to load stats:', e)
  }
}

function handleChanged() {
  loadInitialGraph()
  loadEntities()
  loadStats()
}

function handleAnswer(response) {
  reasoningPaths.value = response.reasoning_paths || []
  // Full chain highlight: flatten all reasoning paths into edge steps
  if (response.reasoning_paths && response.reasoning_paths.length > 0) {
    const allSteps = []
    for (const path of response.reasoning_paths) {
      for (const step of path) {
        allSteps.push(step)
      }
    }
    // If steps have edge_id, use edge-based highlighting
    if (allSteps.length > 0 && allSteps[0].edge_id !== undefined) {
      highlightedPath.value = allSteps
    } else {
      // Fallback to node-based: collect all node IDs
      const nodeIds = new Set()
      for (const step of allSteps) {
        if (step.from_id) nodeIds.add(step.from_id)
        if (step.to_id) nodeIds.add(step.to_id)
        if (step.traversal_from) nodeIds.add(step.traversal_from)
        if (step.traversal_to) nodeIds.add(step.traversal_to)
      }
      highlightedPath.value = [...nodeIds]
    }
  } else {
    highlightedPath.value = []
  }
}

async function handleNodeClick(nodeId) {
  try {
    const { data } = await api.getEntity(nodeId)
    selectedEntity.value = data
  } catch (e) {
    console.error('Failed to load entity:', e)
  }
}

async function handleNodeExpand(nodeId) {
  try {
    const { data } = await api.getNeighbors(nodeId, 1)
    const existingNodeIds = new Set(graphNodes.value.map(n => n.id))
    const existingEdgeIds = new Set(graphEdges.value.map(e => e.id))
    for (const node of data.nodes) {
      if (!existingNodeIds.has(node.id)) {
        graphNodes.value.push({
          id: node.id,
          label: node.name,
          entity_type: node.entity_type,
        })
      }
    }
    for (const edge of data.edges) {
      if (!existingEdgeIds.has(edge.id)) {
        graphEdges.value.push(edge)
      }
    }
  } catch (e) {
    console.error('Failed to expand node:', e)
  }
}

function handleHighlightPath(pathData) {
  cycleEdges.value = []
  highlightedPath.value = pathData
}

function handleColorCommunities(colors) {
  communityColors.value = colors
}

function handleSizeCentrality(scores) {
  centralityScores.value = scores
}

function handleHighlightCycles(edges) {
  highlightedPath.value = []
  cycleEdges.value = edges
}

function handleStepClick(step) {
  // Highlight the specific step's edge
  if (step.edge_id !== undefined) {
    highlightedPath.value = [step]
  } else if (step.from_id && step.to_id) {
    highlightedPath.value = [step.from_id, step.to_id]
  }
  // Focus on the "to" node
  const targetId = step.traversal_to || step.to_id
  if (targetId && graphCanvas.value) {
    graphCanvas.value.focusNode(targetId)
  }
}

async function handleNavigate(entityId) {
  await handleNodeClick(entityId)
  if (graphCanvas.value) {
    graphCanvas.value.focusNode(entityId)
  }
}

onMounted(() => {
  loadInitialGraph()
  loadEntities()
  loadStats()
})
</script>

<style>
.tab-bar {
  display: flex;
  gap: 2px;
  background: var(--border);
  padding: 2px;
  border-radius: 6px;
}
.tab {
  padding: 4px 12px;
  border: none;
  background: transparent;
  font-size: 12px;
  font-weight: 500;
  cursor: pointer;
  border-radius: 4px;
  color: var(--text-secondary);
}
.tab.active {
  background: white;
  color: var(--primary);
  box-shadow: 0 1px 2px rgba(0,0,0,0.05);
}
</style>
