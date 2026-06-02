<template>
  <div class="panel-section">
    <h3>智能问答</h3>
    <div class="form-group">
      <textarea
        class="input"
        v-model="question"
        placeholder="输入自然语言问题，如：A项目的负责人还管哪些项目？"
        @keydown.ctrl.enter="askQuestion"
      ></textarea>
    </div>
    <button class="btn btn-primary" @click="askQuestion" :disabled="loading || !question.trim()">
      {{ loading ? '查询中...' : '提问' }}
    </button>

    <div v-if="loading" class="loading">正在分析问题并查询图谱...</div>

    <div v-if="answer" class="answer-box">
      <div>{{ answer.answer }}</div>
      <div style="margin-top: 8px; font-size: 12px; color: var(--text-secondary);">
        耗时 {{ answer.execution_time_ms }}ms · {{ answer.hops }} 跳查询
      </div>
    </div>

    <div v-if="answer && answer.entities_found && answer.entities_found.length > 0" style="margin-top: 12px;">
      <h3>发现的实体</h3>
      <ul class="entity-list">
        <li v-for="entity in answer.entities_found" :key="entity.id" @click="$emit('entity-click', entity.id)">
          <span>{{ entity.name }}</span>
          <span :class="'tag tag-' + entity.type.toLowerCase()">{{ entity.type }}</span>
        </li>
      </ul>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import apiClient from '../api/index.js'

const emit = defineEmits(['answer-received', 'entity-click'])

const question = ref('')
const answer = ref(null)
const loading = ref(false)

async function askQuestion() {
  if (!question.value.trim() || loading.value) return
  loading.value = true
  answer.value = null
  try {
    const { data } = await apiClient.askQuestion(question.value)
    answer.value = data
    emit('answer-received', data)
  } catch (e) {
    answer.value = { answer: '查询失败：' + (e.response?.data?.detail || e.message), hops: 0, execution_time_ms: 0, entities_found: [] }
  } finally {
    loading.value = false
  }
}
</script>
