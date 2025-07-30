<template>
  <progress
    v-show="showMeter"
    class="volume-meter"
    :value="currentVolume"
    max="100"
  ></progress>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useEvaluationStore } from '@/stores/evaluationStore'

const store = useEvaluationStore()

const currentVolume = computed(() => store.currentVolume)
const showMeter = computed(() => store.isRecording)
</script>

<style scoped>
.volume-meter {
  width: 100%;
  height: 10px;
  margin: 10px 0;
}
</style>
