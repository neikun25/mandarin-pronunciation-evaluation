<template>
  <div class="audio-controls">
    <div v-if="audioError" class="alert alert-danger">
      {{ audioError }}
    </div>

    <button @click="playStandardAudio" :disabled="isGeneratingStandardAudio">
      {{ isGeneratingStandardAudio ? '生成中...' : '🔊 播放标准发音' }}
    </button>
    <button @click="playPinyinAudio" v-if="hasErrors">
      🔊 播放错误拼音
    </button>
    <audio
      ref="standardAudioPlayer"
      controls
      v-if="standardAudioUrl"
      style="display: block; margin-top: 10px;"
    ></audio>
  </div>

  <div class="recording-controls">
    <button @click="startRecording" :disabled="isRecording || !hasMicPermission">
      🎤 {{ isRecording ? '录音中...' : '开始录音' }}
    </button>
    <button @click="stopRecording" :disabled="!isRecording">
      ⏹ 停止
    </button>
    <button @click="playRecording" :disabled="!audioUrl">
      ▶️ 播放录音
    </button>
  </div>

  <div class="status-messages">
    <div v-if="!hasMicPermission" class="alert alert-warning">
      请允许麦克风访问权限以使用录音功能
    </div>
    <div v-if="showLowVolumeWarning" class="alert alert-danger">
      检测到录音音量过低，请靠近麦克风并大声朗读
    </div>
    <div :class="['recording-status', { recording: isRecording }]">
      {{ recordingStatus }}
    </div>
    <div class="recording-time" v-if="recordingTime > 0">
      录音时长: {{ recordingTime }}秒
    </div>
  </div>

  <audio
    ref="audioPlayer"
    controls
    v-if="audioUrl"
    style="display: block; margin-top: 10px;"
  ></audio>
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
const targetText = ref('我爱学习普通话')
const audioError = ref<string | null>(null)

const hasMicPermission = computed(() => store.hasMicPermission)
const isRecording = computed(() => store.isRecording)
const recordingTime = computed(() => store.recordingTime)
const audioUrl = computed(() => store.audioUrl)
const standardAudioUrl = computed(() => store.standardAudioUrl)
const maxVolume = computed(() => store.maxVolume)
const currentVolume = computed(() => store.currentVolume)
const hasErrors = computed(() => store.evaluationData?.mistakes && store.evaluationData.mistakes.length > 0)

const showLowVolumeWarning = computed(() => {
  return currentVolume.value < 10 && maxVolume.value < 20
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
    // 生成音频
    await store.generateStandardAudio(targetText.value)

    if (!standardAudioPlayer.value) {
      throw new Error("音频播放器未初始化")
    }

    // 重置音频播放器
    standardAudioPlayer.value.src = store.standardAudioUrl || ''
    standardAudioPlayer.value.load()

    // 添加错误处理
    standardAudioPlayer.value.onerror = () => {
      audioError.value = "播放音频失败"
    }

    // 尝试播放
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
    // 重置音频以强制重新加载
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
      // 这里需要实现播放单个拼音的功能
      console.log('播放拼音:', pinyin)
      index++
      setTimeout(playNext, 1000) // 1秒间隔
    }
  }

  playNext()
}
</script>

<style scoped>
.audio-controls,
.recording-controls {
  display: flex;
  gap: 10px;
  margin: 15px 0;
  flex-wrap: wrap;
}

button {
  background-color: #3498db;
  color: white;
  border: none;
  padding: 10px 15px;
  border-radius: 4px;
  cursor: pointer;
  font-size: 16px;
  transition: background-color 0.3s;
}

button:hover {
  background-color: #2980b9;
}

button:disabled {
  background-color: #95a5a6;
  cursor: not-allowed;
}

.recording-controls button:nth-child(2) {
  background-color: #e74c3c;
}

.recording-controls button:nth-child(2):hover {
  background-color: #c0392b;
}

.recording-controls button:nth-child(3) {
  background-color: #2ecc71;
}

.recording-controls button:nth-child(3):hover {
  background-color: #27ae60;
}

.status-messages {
  margin: 10px 0;
}

.alert {
  padding: 10px;
  margin-bottom: 15px;
  border-radius: 4px;
}

.alert-warning {
  background-color: #fff3e0;
  color: #e65100;
}

.alert-danger {
  background-color: #ffebee;
  color: #c62828;
}

.recording-status {
  margin: 10px 0;
}

.recording-status.recording {
  color: #e74c3c;
  animation: pulse 1.5s infinite;
}

@keyframes pulse {
  0% { opacity: 1; }
  50% { opacity: 0.5; }
  100% { opacity: 1; }
}

audio {
  width: 100%;
  margin-top: 10px;
}
</style>
