<template>
  <div class="pinyin-comparison">
    <h3>发音对比：</h3>
    <div v-if="pinyinTarget.length > 0" class="pinyin-display">
      <div class="pinyin-row">
        <span
          v-for="(pinyin, index) in pinyinTarget"
          :key="index"
          class="pinyin-char"
          :class="{ error: isPinyinError(index) }"
          @click="playPinyin(pinyin)"
          :title="getPinyinTitle(index)"
        >
          {{ getPinyinBase(pinyin) }}<span class="pinyin-tone">{{ getPinyinTone(pinyin) }}</span>
        </span>
      </div>
      <div class="pinyin-hint">点击红色拼音可播放标准发音</div>
    </div>
    <div v-else class="no-pinyin">
      无拼音对比数据
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useEvaluationStore } from '@/stores/evaluationStore'

const store = useEvaluationStore()

const pinyinTarget = computed(() => store.evaluationData?.pinyin_target || [])
const pinyinActual = computed(() => store.evaluationData?.pinyin_actual || [])

const isPinyinError = (index: number) => {
  if (index >= pinyinTarget.value.length || index >= pinyinActual.value.length) {
    return true
  }
  return pinyinTarget.value[index] !== pinyinActual.value[index]
}

const getPinyinBase = (pinyin: string) => {
  return pinyin.replace(/[0-9]/g, '')
}

const getPinyinTone = (pinyin: string) => {
  const match = pinyin.match(/[0-9]/)
  return match ? match[0] : ''
}

const getPinyinTitle = (index: number) => {
  const target = pinyinTarget.value[index] || ''
  const actual = index < pinyinActual.value.length ? pinyinActual.value[index] : '(缺失)'
  return `标准: ${target} | 实际: ${actual}`
}

const playPinyin = (pinyin: string) => {
  if (!pinyin || !store.evaluationData?.pinyin_audios?.[pinyin]) return

  // 这里需要实现播放单个拼音的功能
  console.log('播放拼音:', pinyin)
}
</script>

<style scoped>
.pinyin-comparison {
  background-color: #ffffff;
  padding: 15px;
  border-radius: 5px;
  margin-top: 10px;
}

.pinyin-display {
  font-size: 18px;
  line-height: 1.6;
  text-align: center;
}

.pinyin-row {
  margin-bottom: 5px;
}

.pinyin-char {
  cursor: pointer;
  padding: 2px 4px;
  border-radius: 3px;
  transition: background-color 0.2s;
  position: relative;
}

.pinyin-char:hover {
  background-color: #e3f2fd;
}

.pinyin-char.error {
  color: #e74c3c;
  font-weight: bold;
  text-decoration: underline;
}

.pinyin-tone {
  font-size: 0.8em;
  vertical-align: super;
  margin-left: 1px;
}

.pinyin-hint {
  font-size: 14px;
  color: #666;
  text-align: center;
  margin-top: 5px;
}

.no-pinyin {
  text-align: center;
  color: #666;
  font-style: italic;
}
</style>
