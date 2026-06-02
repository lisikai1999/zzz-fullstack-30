<template>
  <div class="panel-section" v-if="entity">
    <h3>实体详情</h3>
    <div style="margin-bottom: 8px;">
      <strong>{{ entity.name }}</strong>
      <span :class="'tag tag-' + entity.entity_type.toLowerCase()" style="margin-left: 8px;">{{ entity.entity_type }}</span>
    </div>

    <div v-if="entity.properties && Object.keys(entity.properties).length > 0" style="margin-bottom: 12px;">
      <div v-for="(val, key) in entity.properties" :key="key" style="font-size: 12px; color: var(--text-secondary);">
        {{ key }}: {{ val }}
      </div>
    </div>

    <div v-if="entity.relations_outgoing && entity.relations_outgoing.length > 0">
      <div style="font-size: 12px; font-weight: 500; margin-bottom: 4px;">出向关系</div>
      <ul class="entity-list">
        <li v-for="rel in entity.relations_outgoing" :key="rel.id" @click="$emit('navigate', rel.object_id)">
          <span style="font-size: 12px;">--[{{ rel.predicate }}]--&gt; {{ rel.object_name }}</span>
        </li>
      </ul>
    </div>

    <div v-if="entity.relations_incoming && entity.relations_incoming.length > 0" style="margin-top: 8px;">
      <div style="font-size: 12px; font-weight: 500; margin-bottom: 4px;">入向关系</div>
      <ul class="entity-list">
        <li v-for="rel in entity.relations_incoming" :key="rel.id" @click="$emit('navigate', rel.subject_id)">
          <span style="font-size: 12px;">{{ rel.subject_name }} --[{{ rel.predicate }}]--&gt;</span>
        </li>
      </ul>
    </div>
  </div>
</template>

<script setup>
defineProps({
  entity: { type: Object, default: null },
})
defineEmits(['navigate'])
</script>
