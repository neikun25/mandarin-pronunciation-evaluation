<template>
  <div class="evaluation-result">
    <h3>评估结果：</h3>

    <div v-if="store.isLoading" class="progress-container">
      <p class="progress-animation">正在分析您的发音，请稍候...</p>
      <progress :value="progressValue" max="100"></progress>
    </div>

    <div v-else-if="store.error" class="error-message">
      {{ store.error }}
    </div>

    <div v-else-if="!store.evaluationData" class="initial-message">
      请朗读目标语句并点击"开始录音"按钮
    </div>

    <div v-else class="result-content">
      <div class="score-display" :style="{ color: getScoreColor(store.evaluationData.score) }">
        得分: {{ store.evaluationData.score }}/100
      </div>

      <p><b>目标文本：</b>{{ store.evaluationData.target }}</p>
      <p><b>识别文本：</b>{{ store.evaluationData.transcript }}</p>
      <p><b>评价：</b>{{ store.evaluationData.comment }}</p>

      <div v-if="store.evaluationData.analysis" class="analysis-section">
        <div class="analysis-title">详细分析</div>
        <div class="analysis-grid">
          <div class="analysis-item">
            <span class="analysis-label">文本识别准确率：</span>
            <span class="analysis-value">
              {{ Math.round(store.evaluationData.analysis.text_similarity * 100) }}%
            </span>
          </div>
          <div class="analysis-item">
            <span class="analysis-label">拼音匹配率：</span>
            <span class="analysis-value">
              {{ Math.round(store.evaluationData.analysis.pronunciation_accuracy * 100) }}%
            </span>
          </div>
          <div class="analysis-item">
            <span class="analysis-label">声调准确率：</span>
            <span class="analysis-value">
              {{ Math.round(store.evaluationData.analysis.tone_accuracy * 100) }}%
            </span>
          </div>
          <div class="analysis-item">
            <span class="analysis-label">录音时长：</span>
            <span class="analysis-value">
              {{ store.evaluationData.analysis.duration.toFixed(2) }}秒
            </span>
          </div>
        </div>
      </div>

      <div v-if="store.evaluationData.mistakes && store.evaluationData.mistakes.length > 0" class="mistakes-section">
        <h4>错音提示 ({{ store.evaluationData.mistakes.length }}处)</h4>
        <div v-for="(mistake, index) in store.evaluationData.mistakes" :key="index" class="mistake-item">
          <b>{{ mistake.char }}</b>
          <div>拼音: 标准 <b>{{ mistake.expected }}</b> → 实际 <b>{{ mistake.actual }}</b></div>

          <div v-if="isToneError(mistake)" class="tone-comparison">
            <div class="tone-item">
              <span>标准声调</span>
              <span class="tone-value tone-correct">{{ getTone(mistake.expected) }}</span>
            </div>
            <div class="tone-item">
              <span>实际声调</span>
              <span class="tone-value tone-incorrect">{{ getTone(mistake.actual) }}</span>
            </div>
          </div>
        </div>
      </div>

      <div v-if="store.evaluationData.evaluation_time" class="evaluation-time">
        <small>分析耗时: {{ store.evaluationData.evaluation_time }}秒</small>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'
import { useEvaluationStore } from '@/stores/evaluationStore'

const store = useEvaluationStore()
const progressValue = ref(0)

// 模拟进度条动画
watch(() => store.isLoading, (isLoading) => {
  if (isLoading) {
    progressValue.value = 0
    const interval = setInterval(() => {
      progressValue.value += 5
      if (progressValue.value >= 90) {
        clearInterval(interval)
      }
    }, 300)
  } else {
    progressValue.value = 100
  }
})

const getScoreColor = (score: number) => {
  if (score >= 90) return '#27ae60'
  if (score >= 80) return '#2ecc71'
  if (score >= 70) return '#f39c12'
  if (score >= 60) return '#e67e22'
  return '#e74c3c'
}

const isToneError = (mistake: { expected: string; actual: string }) => {
  const expectedTone = mistake.expected.match(/[0-9]/)?.[0] || ''
  const actualTone = mistake.actual.match(/[0-9]/)?.[0] || ''
  return expectedTone && actualTone && expectedTone !== actualTone
}

const getTone = (pinyin: string) => {
  return pinyin.match(/[0-9]/)?.[0] || ''
}
</script>

<style scoped>
.evaluation-result {
  background: #f9f9f9;
  padding: 15px;
  border-radius: 5px;
  margin-top: 10px;
  border-left: 4px solid #3498db;
}

.progress-container {
  margin: 20px 0;
  text-align: center;
}

.progress-animation {
  animation: pulse 2s ease-in-out infinite;
}

@keyframes pulse {
  0% { opacity: 0.5; }
  50% { opacity: 1; }
  100% { opacity: 0.5; }
}

.error-message {
  color: #e74c3c;
}

.initial-message {
  color: #666;
}

.score-display {
  font-size: 28px;
  font-weight: bold;
  margin: 15px 0;
  text-align: center;
  padding: 10px;
  border-radius: 5px;
}

.analysis-section {
  margin-top: 15px;
  padding: 10px;
  background-color: #f0f7ff;
  border-radius: 5px;
}

.analysis-title {
  font-size: 18px;
  font-weight: bold;
  text-align: center;
  margin-bottom: 10px;
}

.analysis-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
  margin-top: 10px;
}

.analysis-item {
  display: flex;
  justify-content: space-between;
  margin: 5px 0;
}

.analysis-label {
  font-weight: bold;
}

.analysis-value {
  color: #2c3e50;
}

.mistakes-section {
  margin-top: 15px;
}

.mistake-item {
  margin: 5px 0;
  padding: 5px;
  background-color: #ffebee;
  border-radius: 3px;
}

.tone-comparison {
  display: flex;
  margin-top: 5px;
  gap: 10px;
}

.tone-item {
  display: flex;
  flex-direction: column;
  align-items: center;
}

.tone-value {
  font-weight: bold;
  margin-top: 3px;
}

.tone-correct {
  color: #27ae60;
}

.tone-incorrect {
  color: #e74c3c;
}

.evaluation-time {
  margin-top: 15px;
  color: #666;
  font-size: 0.9em;
}

@media (max-width: 600px) {
  .analysis-grid {
    grid-template-columns: 1fr;
  }
}
</style>
