<template>
  <div class="audio-controls">
    <div v-if="audioError" class="alert alert-danger">
      {{ audioError }}
    </div>

    <div class="button-group top-buttons">
      <button
        @click="playStandardAudio"
        :disabled="isGeneratingStandardAudio || !targetText"
        class="standard-audio-button"
      >
        <span class="icon">🔊</span>
        <span class="text">{{ isGeneratingStandardAudio ? '生成中...' : '标准发音' }}</span>
      </button>
      <button
        @click="playPinyinAudio"
        v-if="hasErrors"
        :disabled="!hasErrors"
        class="pinyin-button"
      >
        <span class="icon">📝</span>
        <span class="text">错误拼音</span>
      </button>
    </div>

    <audio
      ref="standardAudioPlayer"
      controls
      v-if="standardAudioUrl"
      class="audio-player"
    ></audio>

    <div class="recording-section">
      <div class="recording-controls">
        <h3 class="section-title">录音练习</h3>
        <div class="button-group recording-buttons">
          <button
            @click="startRecording"
            :disabled="isRecording || !hasMicPermission || !targetText"
            class="main-button record-button"
          >
            <span class="icon">🎤</span>
            <span class="text">{{ isRecording ? '录音中...' : '开始录音' }}</span>
          </button>
          <button
            @click="stopRecording"
            :disabled="!isRecording"
            class="control-button stop-button"
          >
            <span class="icon">⏹</span>
            <span class="text">停止</span>
          </button>
          <button
            @click="playRecording"
            :disabled="!audioUrl"
            class="control-button play-button"
          >
            <span class="icon">▶️</span>
            <span class="text">播放</span>
          </button>
        </div>
      </div>

      <div class="recording-tips">
        <h4 class="tips-title">录音小贴士</h4>
        <ul class="tips-list">
          <li>• 请在安静环境下录音</li>
          <li>• 麦克风距离嘴巴10-15厘米</li>
          <li>• 发音清晰响亮</li>
          <li>• 避免呼吸声直接进入麦克风</li>
        </ul>
      </div>

      <div v-if="isRecording" class="volume-feedback">
        <div class="volume-bar" :style="{ width: Math.min(currentVolume * 2, 100) + '%' }"></div>
        <div class="volume-text">
          当前音量: {{ Math.min(currentVolume * 2, 100).toFixed(0) }}%
          <span v-if="showLowVolumeWarning" class="warning-text">(音量过低)</span>
        </div>
      </div>
    </div>

    <div class="status-messages">
      <div v-if="!hasMicPermission" class="alert alert-warning">
        <span class="alert-icon">⚠️</span>
        请允许麦克风访问权限以使用录音功能
      </div>
      <div :class="['recording-status', { recording: isRecording }]">
        {{ recordingStatus }}
      </div>
      <div class="recording-time" v-if="recordingTime > 0">
        ⏱️ 录音时长: {{ recordingTime }}秒
      </div>
    </div>

    <audio
      ref="audioPlayer"
      controls
      v-if="audioUrl"
      class="audio-player"
    ></audio>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useEvaluationStore } from '@/stores/evaluationStore'
import { useAudioRecorder } from '@/composables/useAudioRecorder'

const store = useEvaluationStore()
const { startRecording, stopRecording, recordingStatus } = useAudioRecorder()

const audioPlayer = ref<HTMLAudioElement | null>(null)
const standardAudioPlayer = ref<HTMLAudioElement | null>(null)
const isGeneratingStandardAudio = ref(false)
const audioError = ref<string | null>(null)

const targetText = computed(() => store.targetText)
const hasMicPermission = computed(() => store.hasMicPermission)
const isRecording = computed(() => store.isRecording)
const recordingTime = computed(() => store.recordingTime)
const audioUrl = computed(() => store.audioUrl)
const standardAudioUrl = computed(() => store.standardAudioUrl)
const maxVolume = computed(() => store.maxVolume)
const currentVolume = computed(() => store.currentVolume)
const hasErrors = computed(() => store.evaluationData?.mistakes && store.evaluationData.mistakes.length > 0)

const showLowVolumeWarning = computed(() => {
  return isRecording.value && currentVolume.value < 10
})

onMounted(() => {
  store.checkMicrophonePermission()
})

const playStandardAudio = async () => {
  if (!targetText.value) {
    audioError.value = "请输入要朗读的文本"
    return
  }

  isGeneratingStandardAudio.value = true
  audioError.value = null

  try {
    await store.generateStandardAudio(targetText.value)

    if (!standardAudioPlayer.value) {
      throw new Error("音频播放器未初始化")
    }

    standardAudioPlayer.value.src = store.standardAudioUrl || ''
    standardAudioPlayer.value.load()

    standardAudioPlayer.value.onerror = () => {
      audioError.value = "播放音频失败"
    }

    await standardAudioPlayer.value.play().catch(e => {
      audioError.value = "播放失败: " + e.message
    })

  } catch (err) {
    console.error('播放标准发音失败:', err)
    audioError.value = err instanceof Error ? err.message : String(err)
  } finally {
    isGeneratingStandardAudio.value = false
  }
}

const playRecording = () => {
  if (audioPlayer.value && store.audioUrl) {
    audioPlayer.value.src = store.audioUrl
    audioPlayer.value.load()

    audioPlayer.value.play().catch(e => {
      audioError.value = "播放录音失败: " + e.message
    })
  }
}

const playPinyinAudio = () => {
  if (!store.evaluationData?.mistakes || store.evaluationData.mistakes.length === 0) return

  let index = 0
  const playNext = () => {
    if (index >= store.evaluationData!.mistakes.length) return

    const mistake = store.evaluationData!.mistakes[index]
    const pinyin = mistake.expected

    if (pinyin) {
      console.log('播放拼音:', pinyin)
      index++
      setTimeout(playNext, 1000)
    }
  }

  playNext()
}
</script>

<style scoped>
.audio-controls {
  display: flex;
  flex-direction: column;
  gap: 20px;
  max-width: 500px;
  margin: 0 auto;
  padding: 20px;
  background: #ffffff;
  border-radius: 12px;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.08);
}

.section-title {
  margin: 0 0 12px 0;
  font-size: 18px;
  color: #333;
  font-weight: 600;
}

.button-group {
  display: flex;
  gap: 10px;
  align-items: center;
}

.top-buttons {
  margin-bottom: 10px;
}

.recording-buttons {
  margin-bottom: 15px;
}

button {
  border: none;
  padding: 10px 16px;
  border-radius: 8px;
  cursor: pointer;
  font-size: 14px;
  transition: all 0.2s ease;
  font-weight: 500;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 42px;
  box-shadow: 0 2px 4px rgba(0,0,0,0.1);
}

.main-button {
  min-width: 140px;
  padding: 12px 20px;
  font-size: 15px;
}

.control-button {
  min-width: 90px;
}

.standard-audio-button {
  background-color: #4285f4;
  color: white;
}

.standard-audio-button:hover:not(:disabled) {
  background-color: #3367d6;
  transform: translateY(-1px);
}

.pinyin-button {
  background-color: #9c27b0;
  color: white;
}

.pinyin-button:hover:not(:disabled) {
  background-color: #7b1fa2;
  transform: translateY(-1px);
}

.record-button {
  background-color: #ff5a5f;
  color: white;
}

.record-button:hover:not(:disabled) {
  background-color: #e53935;
  transform: translateY(-1px);
}

.stop-button {
  background-color: #6c757d;
  color: white;
}

.stop-button:hover:not(:disabled) {
  background-color: #5a6268;
  transform: translateY(-1px);
}

.play-button {
  background-color: #20c997;
  color: white;
}

.play-button:hover:not(:disabled) {
  background-color: #17a2b8;
  transform: translateY(-1px);
}

button:disabled {
  opacity: 0.65;
  transform: none !important;
  box-shadow: none;
  cursor: not-allowed;
}

.icon {
  margin-right: 6px;
  font-size: 16px;
}

.text {
  white-space: nowrap;
}

.recording-tips {
  background: #f8f9fa;
  padding: 14px;
  border-radius: 10px;
  margin: 10px 0;
  border: 1px solid #e9ecef;
}

.tips-title {
  margin: 0 0 8px 0;
  font-size: 15px;
  color: #555;
  font-weight: 500;
}

.tips-list {
  margin: 5px 0 0 0;
  padding: 0;
  font-size: 13px;
  color: #666;
  list-style-type: none;
}

.tips-list li {
  padding: 4px 0;
}

.volume-feedback {
  margin: 15px 0;
  background: #f1f3f5;
  border-radius: 8px;
  height: 26px;
  position: relative;
  width: 100%;
  overflow: hidden;
}

.volume-bar {
  background: linear-gradient(to right, #20c997, #f1c40f);
  height: 100%;
  transition: width 0.2s;
}

.volume-text {
  position: absolute;
  top: 0;
  width: 100%;
  text-align: center;
  font-size: 13px;
  line-height: 26px;
  color: #333;
  font-weight: 500;
}

.warning-text {
  color: #e53935;
  font-weight: bold;
}

.status-messages {
  margin: 10px 0;
}

.alert {
  padding: 12px;
  margin-bottom: 15px;
  border-radius: 8px;
  font-size: 14px;
  display: flex;
  align-items: center;
}

.alert-warning {
  background-color: #fff3e0;
  color: #e65100;
  border: 1px solid #ffe0b2;
}

.alert-danger {
  background-color: #ffebee;
  color: #c62828;
  border: 1px solid #ffcdd2;
}

.alert-icon {
  margin-right: 8px;
  font-size: 18px;
}

.recording-status {
  margin: 10px 0;
  font-size: 14px;
  color: #666;
}

.recording-status.recording {
  color: #e53935;
  animation: pulse 1.5s infinite;
}

.recording-time {
  font-size: 13px;
  color: #666;
  display: flex;
  align-items: center;
}

.audio-player {
  width: 100%;
  margin-top: 10px;
  border-radius: 8px;
  background: #f1f3f5;
}

@keyframes pulse {
  0% { opacity: 1; }
  50% { opacity: 0.6; }
  100% { opacity: 1; }
}

@media (max-width: 480px) {
  .button-group {
    flex-wrap: wrap;
  }

  .main-button,
  .control-button {
    min-width: calc(50% - 5px);
    flex-grow: 1;
  }

  .audio-controls {
    padding: 15px;
  }
}
</style>
