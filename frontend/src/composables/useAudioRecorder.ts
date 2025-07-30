import { ref, onUnmounted } from 'vue'
import { useEvaluationStore } from '@/stores/evaluationStore'

export function useAudioRecorder() {
  const store = useEvaluationStore()
  let mediaRecorder: MediaRecorder | null = null
  let audioChunks: Blob[] = []
  let audioContext: AudioContext | null = null
  let analyser: AnalyserNode | null = null
  let microphone: MediaStreamAudioSourceNode | null = null
  let volumeCheckInterval: number | null = null
  let recordingInterval: number | null = null
  const recordingStatus = ref('')

  const startRecording = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          echoCancellation: true,
          noiseSuppression: false,
          autoGainControl: false
        }
      })

      // 设置音频分析
      audioContext = new AudioContext()
      analyser = audioContext.createAnalyser()
      analyser.fftSize = 32
      microphone = audioContext.createMediaStreamSource(stream)
      microphone.connect(analyser)

      // 开始音量检测
      store.maxVolume = 0
      volumeCheckInterval = window.setInterval(checkVolume, 100)

      mediaRecorder = new MediaRecorder(stream)
      audioChunks = []

      mediaRecorder.ondataavailable = (e) => {
        audioChunks.push(e.data)
      }

      mediaRecorder.onstop = async () => {
        if (volumeCheckInterval) {
          clearInterval(volumeCheckInterval)
        }

        recordingStatus.value = '录音已停止'

        if (recordingInterval) {
          clearInterval(recordingInterval)
          store.recordingTime = 0
        }

        // 检查录音质量
        if (store.maxVolume < 10) {
          recordingStatus.value = '录音音量过低，无法分析'
          return
        }

        store.audioBlob = new Blob(audioChunks, { type: 'audio/webm' })
        store.audioUrl = URL.createObjectURL(store.audioBlob)
      }

      mediaRecorder.start()
      store.isRecording = true
      recordingStatus.value = '录音中...'

      // 更新录音时间
      const startTime = Date.now()
      recordingInterval = window.setInterval(() => {
        store.recordingTime = Math.floor((Date.now() - startTime) / 1000)
      }, 1000)

    } catch (err) {
      console.error('录音启动失败:', err)
      recordingStatus.value = `录音失败: ${err instanceof Error ? err.message : String(err)}`
      store.isRecording = false
    }
  }

  const stopRecording = () => {
    if (mediaRecorder && mediaRecorder.state !== 'inactive') {
      mediaRecorder.stop()
      store.isRecording = false

      // 停止所有音轨和音频分析
      if (microphone) {
        microphone.disconnect()
      }
      if (audioContext) {
        audioContext.close()
      }
      if (volumeCheckInterval) {
        clearInterval(volumeCheckInterval)
      }
    }
  }

  const checkVolume = () => {
    if (!analyser) return

    const dataArray = new Uint8Array(analyser.frequencyBinCount)
    analyser.getByteFrequencyData(dataArray)

    let sum = 0
    for (let i = 0; i < dataArray.length; i++) {
      sum += dataArray[i]
    }
    const average = sum / dataArray.length
    store.maxVolume = Math.max(store.maxVolume, average)
    store.currentVolume = average
  }

  onUnmounted(() => {
    if (volumeCheckInterval) clearInterval(volumeCheckInterval)
    if (recordingInterval) clearInterval(recordingInterval)
    if (mediaRecorder && mediaRecorder.state !== 'inactive') {
      mediaRecorder.stop()
    }
  })

  return {
    startRecording,
    stopRecording,
    recordingStatus
  }
}
