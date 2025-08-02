<template>
  <div class="container">
    <h1>普通话发音评分系统</h1>

    <div class="input-group">
      <label for="target">目标语句：</label>
      <input
        id="target"
        type="text"
        v-model="targetText"
        placeholder="请输入要朗读的文本"
        @input="updateTargetText"
      />
    </div>

    <AudioControls />
    <VolumeMeter />

    <EvaluationResult />
    <PinyinComparison />
  </div>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import { useEvaluationStore } from '@/stores/evaluationStore'
import AudioControls from '@/components/AudioControls.vue'
import VolumeMeter from '@/components/VolumeMeter.vue'
import EvaluationResult from '@/components/EvaluationResult.vue'
import PinyinComparison from '@/components/PinyinComparison.vue'

const store = useEvaluationStore()
const targetText = computed({
  get: () => store.targetText,
  set: (value) => store.setTargetText(value)
})

const updateTargetText = () => {
  store.setTargetText(targetText.value)
}
</script>

<style scoped>
.container {
  font-family: 'PingFang SC', 'Microsoft YaHei', sans-serif;
  margin: 0 auto;
  padding: 20px;
  max-width: 800px;
  background-color: white;
  border-radius: 8px;
  box-shadow: 0 2px 10px rgba(0, 0, 0, 0.1);
}

h1 {
  color: #2c3e50;
  text-align: center;
  margin-bottom: 30px;
}

.input-group {
  margin-bottom: 15px;
}

label {
  display: block;
  margin-bottom: 5px;
  font-weight: bold;
}

input[type="text"] {
  width: 100%;
  padding: 8px;
  border: 1px solid #ddd;
  border-radius: 4px;
  font-size: 16px;
}

@media (max-width: 600px) {
  .container {
    padding: 10px;
  }
}
</style>
