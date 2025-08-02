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
          noiseSuppression: true,
          autoGainControl: true
        }
      })

      audioContext = new AudioContext()
      analyser = audioContext.createAnalyser()
      analyser.fftSize = 256
      microphone = audioContext.createMediaStreamSource(stream)
      microphone.connect(analyser)

      store.maxVolume = 0
      store.currentVolume = 0
      volumeCheckInterval = window.setInterval(() => {
        const dataArray = new Uint8Array(analyser!.frequencyBinCount)
        analyser!.getByteFrequencyData(dataArray)

        const sum = dataArray.reduce((a, b) => a + b, 0)
        const average = sum / dataArray.length
        store.currentVolume = average
        store.maxVolume = Math.max(store.maxVolume, average)

        if (average < 10) {
          recordingStatus.value = '音量过低，请靠近麦克风'
        } else {
          recordingStatus.value = '录音中...'
        }
      }, 200)

      mediaRecorder = new MediaRecorder(stream)
      audioChunks = []

      mediaRecorder.ondataavailable = (e) => {
        audioChunks.push(e.data)
      }

      mediaRecorder.onstop = async () => {
        if (volumeCheckInterval) clearInterval(volumeCheckInterval)
        if (recordingInterval) clearInterval(recordingInterval)

        store.audioBlob = new Blob(audioChunks, { type: 'audio/webm' })
        store.audioUrl = URL.createObjectURL(store.audioBlob)

        if (store.audioBlob && store.targetText) {
          try {
            await store.evaluateAudio(store.audioBlob, store.targetText)
            recordingStatus.value = '评估完成'
          } catch (error) {
            recordingStatus.value = '评估失败'
            console.error('评估失败:', error)
          }
        }
      }

      mediaRecorder.start()
      store.isRecording = true
      recordingStatus.value = '录音中...'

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

      if (microphone) microphone.disconnect()
      if (audioContext) audioContext.close()
      if (volumeCheckInterval) clearInterval(volumeCheckInterval)
    }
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
