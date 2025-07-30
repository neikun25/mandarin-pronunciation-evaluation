import { defineStore } from 'pinia'
import { ref } from 'vue'
import axios from 'axios'

interface Mistake {
  char: string
  expected: string
  actual: string
}

interface AudioQuality {
  noise_level?: number
  sample_rate?: number
  bit_depth?: number
  channels?: number
  signal_to_noise_ratio?: number
  // 其他可能的音频质量指标
}

interface EvaluationData {
  target: string
  transcript: string
  score: number
  comment: string
  mistakes: Mistake[]
  pinyin_target: string[]
  pinyin_actual: string[]
  analysis: {
    duration: number
    text_similarity: number
    pronunciation_accuracy: number
    tone_accuracy: number
    mistakes_count: number
    audio_quality: AudioQuality
  }
  evaluation_time: number
  standard_audio?: string
  pinyin_audios?: Record<string, string>
}

export const useEvaluationStore = defineStore('evaluation', () => {
  const evaluationData = ref<EvaluationData | null>(null)
  const isLoading = ref(false)
  const error = ref<string | null>(null)
  const isRecording = ref(false)
  const recordingTime = ref(0)
  const audioBlob = ref<Blob | null>(null)
  const audioUrl = ref<string>('')
  const standardAudioUrl = ref<string>('')
  const maxVolume = ref(0)
  const currentVolume = ref(0)
  const hasMicPermission = ref(false)

  const checkMicrophonePermission = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      stream.getTracks().forEach(track => track.stop())
      hasMicPermission.value = true
    } catch (err) {
      hasMicPermission.value = false
      console.error('麦克风权限被拒绝:', err)
    }
  }

  const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '';
  const generateStandardAudio = async (text: string) => {
  try {
    const response = await axios.post(`${API_BASE_URL}/api/generate_audio`, {
      text
    }, {
      headers: {
        'Content-Type': 'application/json'
      }
    });

    if (!response.data.audio_data) {
      throw new Error(response.data.error || '音频生成失败');
    }

    // 解码base64音频数据
    const binaryString = atob(response.data.audio_data);
    const bytes = new Uint8Array(binaryString.length);
    for (let i = 0; i < binaryString.length; i++) {
      bytes[i] = binaryString.charCodeAt(i);
    }

    // 创建Blob URL
    const blob = new Blob([bytes], { type: 'audio/mp3' });
    const url = URL.createObjectURL(blob);

    standardAudioUrl.value = url;
    return url;
  } catch (err) {
    console.error('生成标准发音失败:', err);
    throw new Error('无法生成标准发音: ' + (err instanceof Error ? err.message : String(err)));
  }
  };

  const evaluateAudio = async (audioBlob: Blob, targetText: string) => {
    isLoading.value = true
    error.value = null

    try {
      const formData = new FormData()
      formData.append('audio', audioBlob, 'recording.webm')
      formData.append('target', targetText)

      const response = await axios.post('/api/evaluate', formData, {
        headers: {
          'Content-Type': 'multipart/form-data',
          'Accept': 'application/json'
        }
      })

      evaluationData.value = response.data
      return response.data
    } catch (err) {
      error.value = '评估失败，请重试'
      console.error('评估请求失败:', err)
      throw err
    } finally {
      isLoading.value = false
    }
  }

  return {
    evaluationData,
    isLoading,
    error,
    isRecording,
    recordingTime,
    audioBlob,
    audioUrl,
    standardAudioUrl,
    maxVolume,
    currentVolume,
    hasMicPermission,
    checkMicrophonePermission,
    generateStandardAudio,
    evaluateAudio
  }
})
