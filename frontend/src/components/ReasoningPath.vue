<template>
  <div class="panel-section" v-if="paths && paths.length > 0">
    <h3>推理路径</h3>
    <div v-for="(path, pIdx) in paths" :key="pIdx" style="margin-bottom: 12px; padding-bottom: 8px; border-bottom: 1px solid var(--border);">
      <div style="font-size: 11px; color: var(--text-secondary); margin-bottom: 4px;">路径 {{ pIdx + 1 }}</div>
      <div v-for="(step, sIdx) in path" :key="sIdx" class="path-step" @click="$emit('step-click', step)">
        <span class="node">{{ step.from_name || step.from_id }}</span>
        <span class="edge">--[{{ step.relation || step.predicate }}]--&gt;</span>
        <span class="node">{{ step.to_name || step.to_id }}</span>
      </div>
    </div>
  </div>
</template>

<script setup>
defineProps({
  paths: { type: Array, default: () => [] },
})
defineEmits(['step-click'])
</script>
