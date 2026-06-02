<template>
  <div>
    <div class="panel-section">
      <h3>最短路径</h3>
      <div class="form-group">
        <label>起点实体</label>
        <select class="input" v-model="pathFrom">
          <option value="">选择实体...</option>
          <option v-for="e in entities" :key="e.id" :value="e.id">{{ e.name }}</option>
        </select>
      </div>
      <div class="form-group">
        <label>终点实体</label>
        <select class="input" v-model="pathTo">
          <option value="">选择实体...</option>
          <option v-for="e in entities" :key="e.id" :value="e.id">{{ e.name }}</option>
        </select>
      </div>
      <button class="btn btn-primary btn-sm" @click="findPath" :disabled="!pathFrom || !pathTo || pathLoading">
        {{ pathLoading ? '查找中...' : '查找路径' }}
      </button>
      <div v-if="pathResult" style="margin-top: 8px; font-size: 13px;">
        <div style="color: var(--success);">路径长度: {{ pathResult.length }}</div>
        <div class="path-step" v-for="(edge, idx) in pathResult.edges" :key="idx">
          <span class="node">{{ pathResult.path[idx]?.name }}</span>
          <span class="edge">--[{{ edge.predicate }}]--&gt;</span>
          <span class="node" v-if="idx === pathResult.edges.length - 1">{{ pathResult.path[idx + 1]?.name }}</span>
        </div>
      </div>
      <div v-if="pathError" style="margin-top: 8px; font-size: 12px; color: var(--danger);">{{ pathError }}</div>
    </div>

    <div class="panel-section">
      <h3>中心性分析</h3>
      <div class="form-group">
        <select class="input" v-model="centralityMetric">
          <option value="degree">度中心性</option>
          <option value="pagerank">PageRank</option>
        </select>
      </div>
      <button class="btn btn-primary btn-sm" @click="computeCentrality" :disabled="centralityLoading">
        {{ centralityLoading ? '计算中...' : '计算' }}
      </button>
      <div v-if="centralityResult.length > 0" style="margin-top: 8px;">
        <div v-for="(item, idx) in centralityResult.slice(0, 10)" :key="idx" style="font-size: 12px; display: flex; justify-content: space-between; padding: 3px 0;">
          <span>{{ item.name }}</span>
          <span style="color: var(--primary); font-weight: 500;">{{ item.score || item.total_centrality || 0 }}</span>
        </div>
      </div>
    </div>

    <div class="panel-section">
      <h3>社区发现</h3>
      <button class="btn btn-primary btn-sm" @click="detectCommunities" :disabled="communityLoading">
        {{ communityLoading ? '检测中...' : '检测社区' }}
      </button>
      <div v-if="communityResult" style="margin-top: 8px;">
        <div style="font-size: 12px; color: var(--text-secondary); margin-bottom: 4px;">
          发现 {{ communityResult.num_communities }} 个社区
        </div>
        <div v-for="(c, idx) in communityResult.communities.slice(0, 8)" :key="idx"
             style="font-size: 12px; padding: 4px 0; border-bottom: 1px solid var(--border);">
          <strong>社区 {{ idx + 1 }}</strong> ({{ c.size }}个成员):
          {{ c.members.map(m => m.name).join('、') }}
        </div>
      </div>
    </div>

    <div class="panel-section">
      <h3>环路检测</h3>
      <button class="btn btn-sm" style="background: #fef2f2; color: #dc2626; border: 1px solid #fecaca;" @click="detectCycles" :disabled="cycleLoading">
        {{ cycleLoading ? '检测中...' : '检测环路' }}
      </button>
      <div v-if="cycleResult" style="margin-top: 8px;">
        <div v-if="cycleResult.has_cycles" style="font-size: 12px; color: var(--danger); margin-bottom: 4px;">
          发现 {{ cycleResult.num_cycles }} 条环路
        </div>
        <div v-else style="font-size: 12px; color: var(--success);">
          图中无环路
        </div>
        <div v-for="(cycle, idx) in cycleResult.cycles.slice(0, 5)" :key="idx"
             style="font-size: 12px; padding: 4px 0; border-bottom: 1px solid var(--border);">
          <strong>环路 {{ idx + 1 }}:</strong>
          <span v-for="(edge, eIdx) in cycle.edges" :key="eIdx">
            {{ edge.from_name }}<span class="edge" style="margin: 0 2px;">→[{{ edge.relation }}]→</span>
          </span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import apiClient from '../api/index.js'

const props = defineProps({
  entities: { type: Array, default: () => [] },
})
const emit = defineEmits(['highlight-path', 'color-communities', 'size-centrality', 'highlight-cycles'])

const pathFrom = ref('')
const pathTo = ref('')
const pathLoading = ref(false)
const pathResult = ref(null)
const pathError = ref('')

const centralityMetric = ref('degree')
const centralityLoading = ref(false)
const centralityResult = ref([])

const communityLoading = ref(false)
const communityResult = ref(null)

const cycleLoading = ref(false)
const cycleResult = ref(null)

async function findPath() {
  if (!pathFrom.value || !pathTo.value) return
  pathLoading.value = true
  pathResult.value = null
  pathError.value = ''
  try {
    const { data } = await apiClient.getShortestPath(pathFrom.value, pathTo.value)
    pathResult.value = data
    // Emit edge-based path for full chain highlighting
    emit('highlight-path', data.edges)
  } catch (e) {
    pathError.value = e.response?.data?.detail || '未找到路径'
  } finally {
    pathLoading.value = false
  }
}

async function computeCentrality() {
  centralityLoading.value = true
  try {
    const { data } = await apiClient.getCentrality(centralityMetric.value)
    centralityResult.value = data.scores
    const scores = {}
    for (const item of data.scores) {
      scores[item.entity_id] = item.score || item.total_centrality || 0
    }
    emit('size-centrality', scores)
  } catch (e) {
    console.error('Centrality error:', e)
  } finally {
    centralityLoading.value = false
  }
}

async function detectCommunities() {
  communityLoading.value = true
  try {
    const { data } = await apiClient.getCommunities()
    communityResult.value = data
    const colors = {}
    data.communities.forEach((c, idx) => {
      for (const member of c.members) {
        colors[member.id] = idx
      }
    })
    emit('color-communities', colors)
  } catch (e) {
    console.error('Community error:', e)
  } finally {
    communityLoading.value = false
  }
}

async function detectCycles() {
  cycleLoading.value = true
  try {
    const { data } = await apiClient.getCycles()
    cycleResult.value = data
    if (data.has_cycles) {
      // Collect all edges from all cycles for highlighting
      const allEdges = []
      for (const cycle of data.cycles) {
        allEdges.push(...cycle.edges)
      }
      emit('highlight-cycles', allEdges)
    }
  } catch (e) {
    console.error('Cycle detection error:', e)
  } finally {
    cycleLoading.value = false
  }
}
</script>
