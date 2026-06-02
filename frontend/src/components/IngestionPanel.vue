<template>
  <div class="panel-section">
    <h3>数据导入</h3>
    <div class="form-group">
      <label>文本抽取（从自然语言中提取实体和关系）</label>
      <textarea
        class="input"
        v-model="text"
        placeholder="输入文本，如：张三负责A项目。A项目属于研发部。"
      ></textarea>
    </div>
    <button class="btn btn-primary btn-sm" @click="ingestText" :disabled="loading || !text.trim()">
      {{ loading ? '抽取中...' : '抽取实体关系' }}
    </button>

    <div v-if="result" style="margin-top: 8px; font-size: 12px;">
      <div style="color: var(--success);">
        抽取完成：{{ result.entities.length }} 个实体，{{ result.relations.length }} 条关系
      </div>
      <div v-if="result.entities.length > 0" style="margin-top: 4px;">
        <strong>实体：</strong>{{ result.entities.map(e => e.name).join('、') }}
      </div>
      <div v-if="result.relations.length > 0" style="margin-top: 4px;">
        <strong>关系：</strong>
        <div v-for="r in result.relations" :key="r.id" style="padding-left: 8px;">
          {{ r.subject }} → [{{ r.predicate }}] → {{ r.object }}
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import apiClient from '../api/index.js'

const emit = defineEmits(['ingested'])

const text = ref('')
const loading = ref(false)
const result = ref(null)

async function ingestText() {
  if (!text.value.trim() || loading.value) return
  loading.value = true
  result.value = null
  try {
    const { data } = await apiClient.ingestText(text.value)
    result.value = data
    emit('ingested')
  } catch (e) {
    console.error('Ingestion error:', e)
  } finally {
    loading.value = false
  }
}
</script>
