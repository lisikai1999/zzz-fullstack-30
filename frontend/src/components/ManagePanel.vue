<template>
  <div>
    <div class="panel-section">
      <h3>新增实体</h3>
      <div class="form-group">
        <label>名称</label>
        <input class="input" v-model="newEntity.name" placeholder="实体名称" />
      </div>
      <div class="form-group">
        <label>类型</label>
        <select class="input" v-model="newEntity.entity_type">
          <option value="Person">人员 (Person)</option>
          <option value="Project">项目 (Project)</option>
          <option value="Product">产品 (Product)</option>
          <option value="Department">部门 (Department)</option>
          <option value="Component">组件 (Component)</option>
          <option value="Entity">其他 (Entity)</option>
        </select>
      </div>
      <button class="btn btn-primary btn-sm" @click="createEntity" :disabled="!newEntity.name.trim()">
        创建实体
      </button>
      <div v-if="entityMsg" :class="entityMsgClass" style="margin-top: 6px; font-size: 12px;">{{ entityMsg }}</div>
    </div>

    <div class="panel-section">
      <h3>新增关系</h3>
      <div class="form-group">
        <label>主体（From）</label>
        <select class="input" v-model="newRelation.subject_id">
          <option value="">选择实体...</option>
          <option v-for="e in entities" :key="e.id" :value="e.id">{{ e.name }} ({{ e.entity_type }})</option>
        </select>
      </div>
      <div class="form-group">
        <label>关系谓词</label>
        <input class="input" v-model="newRelation.predicate" placeholder="如：负责、依赖、属于" />
      </div>
      <div class="form-group">
        <label>客体（To）</label>
        <select class="input" v-model="newRelation.object_id">
          <option value="">选择实体...</option>
          <option v-for="e in entities" :key="e.id" :value="e.id">{{ e.name }} ({{ e.entity_type }})</option>
        </select>
      </div>
      <button class="btn btn-primary btn-sm" @click="createRelation" :disabled="!newRelation.subject_id || !newRelation.predicate.trim() || !newRelation.object_id">
        创建关系
      </button>
      <div v-if="relationMsg" :class="relationMsgClass" style="margin-top: 6px; font-size: 12px;">{{ relationMsg }}</div>
    </div>

    <div class="panel-section">
      <h3>删除管理</h3>
      <div class="form-group">
        <label>删除实体</label>
        <div style="display: flex; gap: 4px;">
          <select class="input" v-model="deleteEntityId" style="flex: 1;">
            <option value="">选择要删除的实体...</option>
            <option v-for="e in entities" :key="e.id" :value="e.id">{{ e.name }} ({{ e.entity_type }})</option>
          </select>
          <button class="btn btn-sm" style="background: #fef2f2; color: #dc2626; border: 1px solid #fecaca; white-space: nowrap;" @click="handleDeleteEntity" :disabled="!deleteEntityId">
            删除
          </button>
        </div>
      </div>
      <div class="form-group">
        <label>删除关系</label>
        <div style="display: flex; gap: 4px;">
          <select class="input" v-model="deleteRelationId" style="flex: 1;">
            <option value="">选择要删除的关系...</option>
            <option v-for="r in relations" :key="r.id" :value="r.id">{{ r.subject_name }} →[{{ r.predicate }}]→ {{ r.object_name }}</option>
          </select>
          <button class="btn btn-sm" style="background: #fef2f2; color: #dc2626; border: 1px solid #fecaca; white-space: nowrap;" @click="handleDeleteRelation" :disabled="!deleteRelationId">
            删除
          </button>
        </div>
      </div>
      <div v-if="deleteMsg" :class="deleteMsgClass" style="margin-top: 6px; font-size: 12px;">{{ deleteMsg }}</div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import apiClient from '../api/index.js'

const props = defineProps({
  entities: { type: Array, default: () => [] },
})
const emit = defineEmits(['changed'])

const newEntity = ref({ name: '', entity_type: 'Person' })
const entityMsg = ref('')
const entityMsgClass = ref('')

const newRelation = ref({ subject_id: '', predicate: '', object_id: '' })
const relationMsg = ref('')
const relationMsgClass = ref('')

const deleteEntityId = ref('')
const deleteRelationId = ref('')
const deleteMsg = ref('')
const deleteMsgClass = ref('')

const relations = ref([])

async function loadRelations() {
  try {
    const { data } = await apiClient.getRelations({ limit: 500 })
    relations.value = data
  } catch (e) {
    console.error(e)
  }
}

async function createEntity() {
  try {
    await apiClient.createEntity({ name: newEntity.value.name, entity_type: newEntity.value.entity_type, properties: {} })
    entityMsg.value = `实体"${newEntity.value.name}"创建成功`
    entityMsgClass.value = 'msg-success'
    newEntity.value.name = ''
    emit('changed')
  } catch (e) {
    entityMsg.value = e.response?.data?.detail || '创建失败'
    entityMsgClass.value = 'msg-error'
  }
}

async function createRelation() {
  try {
    await apiClient.createRelation({
      subject_id: Number(newRelation.value.subject_id),
      predicate: newRelation.value.predicate,
      object_id: Number(newRelation.value.object_id),
    })
    relationMsg.value = '关系创建成功'
    relationMsgClass.value = 'msg-success'
    newRelation.value.predicate = ''
    emit('changed')
    loadRelations()
  } catch (e) {
    relationMsg.value = e.response?.data?.detail || '创建失败'
    relationMsgClass.value = 'msg-error'
  }
}

async function handleDeleteEntity() {
  if (!deleteEntityId.value) return
  const entity = props.entities.find(e => e.id === Number(deleteEntityId.value))
  if (!confirm(`确定删除实体"${entity?.name}"？相关关系将一并删除。`)) return
  try {
    await apiClient.deleteEntity(deleteEntityId.value)
    deleteMsg.value = '实体已删除'
    deleteMsgClass.value = 'msg-success'
    deleteEntityId.value = ''
    emit('changed')
    loadRelations()
  } catch (e) {
    deleteMsg.value = e.response?.data?.detail || '删除失败'
    deleteMsgClass.value = 'msg-error'
  }
}

async function handleDeleteRelation() {
  if (!deleteRelationId.value) return
  if (!confirm('确定删除该关系？')) return
  try {
    await apiClient.deleteRelation(deleteRelationId.value)
    deleteMsg.value = '关系已删除'
    deleteMsgClass.value = 'msg-success'
    deleteRelationId.value = ''
    emit('changed')
    loadRelations()
  } catch (e) {
    deleteMsg.value = e.response?.data?.detail || '删除失败'
    deleteMsgClass.value = 'msg-error'
  }
}

onMounted(() => {
  loadRelations()
})
</script>

<style scoped>
.msg-success { color: var(--success); }
.msg-error { color: var(--danger); }
</style>
