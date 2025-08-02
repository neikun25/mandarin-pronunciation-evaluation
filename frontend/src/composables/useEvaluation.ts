import { ref } from 'vue'
import axios from 'axios'
import { useEvaluationStore } from '@/stores/evaluationStore'

export function useEvaluation() {
  const store = useEvaluationStore()
  const progress = ref(0)
  const isEvaluating = ref(false)

  const evaluateAudio = async (audioBlob: Blob, targetText: string) => {
    try {
      isEvaluating.value = true
      store.setLoading(true)
      progress.value = 0

      const formData = new FormData()
      formData.append('audio', audioBlob, 'audio.webm')
      formData.append('target', targetText)

      // 模拟进度更新
      const progressInterval = setInterval(() => {
        progress.value = Math.min(progress.value + 5, 90)
      }, 300)

      const response = await axios.post('/evaluate', formData, {
        headers: {
          'Content-Type': 'multipart/form-data',
          'Accept': 'application/json'
        }
      })

      clearInterval(progressInterval)
      progress.value = 100

      store.setResult(response.data)
      return response.data
    } catch (error) {
      store.setError('评估失败，请重试')
      throw error
    } finally {
      isEvaluating.value = false
      store.setLoading(false)
    }
  }

  const generateStandardAudio = async (text: string) => {
    try {
      const response = await axios.post('/generate_audio', { text })
      return response.data.audio_data
    } catch (error) {
      console.error('获取标准发音失败:', error)
      throw error
    }
  }

  return {
    progress,
    isEvaluating,
    evaluateAudio,
    generateStandardAudio
  }
}
